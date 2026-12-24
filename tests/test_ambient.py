"""Ambient lights of the user picker (lib/ambient.py)."""
import time
import types

import pytest

from lib import ambient as amb
from touch_harness import make_client

COUNT = 176


class Strip:
    def __init__(self):
        self.now, self.shown = [0] * COUNT, []

    def numPixels(self):
        return COUNT

    def setPixelColor(self, i, color):
        self.now[i] = int(color)

    def show(self):
        self.shown.append(list(self.now))


@pytest.fixture
def env(tmp_path):
    client, state = make_client(str(tmp_path))
    before = {k: getattr(state, k, None) for k in ("ledstrip", "ledsettings", "usersettings")}
    saved = {}
    state.menu.is_animation_running = False
    state.ledstrip = types.SimpleNamespace(strip=Strip(), led_number=COUNT, keylist=[0] * COUNT, keylist_status=[0] * COUNT)
    state.ledsettings = types.SimpleNamespace(led_animation_brightness_percent=50, adjacent_mode="Off", backlight_stopped=True)
    state.usersettings = types.SimpleNamespace(get_setting_value=saved.get, change_setting_value=saved.__setitem__)
    yield types.SimpleNamespace(client=client, state=state, saved=saved, strip=state.ledstrip.strip,
                                post=lambda **b: client.post("/touch/api/ambient", json=b))
    amb.ambient.stop(state)
    amb.ambient.speed = amb.DEFAULT_SPEED
    for k, v in before.items():
        setattr(state, k, v)


def _until(ok):
    end = time.monotonic() + 3
    while not ok():
        assert time.monotonic() < end, "timeout"
        time.sleep(0.01)


@pytest.mark.parametrize("effect", amb.EFFECTS)
def test_every_effect_is_valid_lit_and_smooth(effect):
    draw = amb.EFFECTS[effect][1]
    fastest = amb.FRAME * amb.SPEEDS[-1]
    before = None
    for k in range(300):
        frame = draw(k * fastest, COUNT)
        assert len(frame) == COUNT and all(0 <= c <= 255.01 for p in frame for c in p)
        assert any(max(p) > 25 for p in frame)
        level = sum(map(sum, frame)) / COUNT / 3
        assert before is None or abs(level - before) < 20      # the whole strip never flashes
        before = level
    assert draw(3.0, 1) and (effect == "calida" or draw(0, COUNT) != draw(2.0, COUNT))


def test_there_are_ten():
    assert len(amb.EFFECTS) == 10


def test_start_change_speed_and_off(env):
    assert env.post(effect="calida").get_json() == {"success": True, "effect": "calida", "speed": 5, "brightness": 50}
    _until(lambda: env.strip.shown)
    assert env.strip.shown[-1][0] == (127 << 16) + (67 << 8) + 20        # at the brightness of the settings
    thread = amb.ambient._thread
    assert env.post(effect="aurora", speed=10).get_json()["effect"] == "aurora"
    assert amb.ambient._thread is thread and env.saved["ambient_speed"] == 10
    assert env.post(effect=None).get_json()["effect"] is None
    assert not any(env.strip.shown[-1]) and not env.state.menu.is_animation_running


def test_keys_being_played_keep_their_light(env):
    env.state.ledstrip.keylist_status[7] = 1
    env.post(effect="calida")
    _until(lambda: env.strip.shown)
    assert env.strip.shown[-1][7] == 0 and env.strip.shown[-1][8]


def test_choosing_a_user_or_playing_turns_it_off(env):
    pid = env.state.profile_manager.create_profile("Toni")
    env.post(effect="olas")
    assert env.client.post("/touch/api/select", json={"profile_id": pid}).status_code == 200
    assert amb.ambient.running() is None
    env.post(effect="olas")
    env.state.learning.is_started_midi = True
    _until(lambda: amb.ambient.running() is None)
    assert env.post(effect="olas").get_json()["error"] == "busy"


def test_the_old_menu_stops_it_like_its_own_animations(env):
    from lib.functions import stop_animations
    env.post(effect="olas")
    stop_animations(env.state.menu)
    assert amb.ambient.running() is None


def test_bad_requests(env):
    for body in ({}, {"effect": "x"}, {"effect": 3}, {"speed": 0}, {"speed": 11}, {"speed": True}, {"speed": "2"}, {"brightness": 0}, {"brightness": 101}, {"brightness": True}, {"speed": 11, "brightness": 90}, {"speed": 2, "brightness": 4}, {"other": 1}):
        assert env.post(**body).status_code == 400
    assert amb.ambient.running() is None and not env.saved


def test_brightness_changes_at_once_and_is_saved(env):
    env.post(effect="calida")
    assert env.post(brightness=100).get_json()["brightness"] == 100
    _until(lambda: env.strip.shown and env.strip.shown[-1][0] == (255 << 16) + (135 << 8) + 40)
    assert env.saved["led_animation_brightness_percent"] == 100


def test_the_picker_offers_them(env):
    env.state.admin_auth.set_first_pin("4826")
    html = env.client.get("/touch").data.decode()
    assert html.count('class="amb-tile"') == 10 and "Luces de ambiente" in html
    assert html.count("x-data='") + html.count('x-data="pick') == 1      # a nested one would break «Ajustes»


def test_the_strip_test_shows_pure_colours_on_every_led():
    seen = [set() for _ in range(COUNT)]
    heads, turns = [], []
    for k in range(int(amb.TEST_SECONDS / amb.FRAME)):
        frame = amb.strip_test(k * amb.FRAME, COUNT)
        assert len(frame) == COUNT and all(0 <= c <= 255.01 for p in frame for c in p)
        for i, p in enumerate(frame):
            if p in amb.TEST_COLORS:
                seen[i].add(p)
        if k * amb.FRAME < 10 and any(map(any, frame)):
            heads.append(max(range(COUNT), key=lambda i: sum(frame[i])))
    assert all(s == set(amb.TEST_COLORS) for s in seen)
    middle = heads.index(max(heads))
    assert heads[0] < 10 and heads[-1] < 10 and max(heads) > COUNT - 10 and middle > len(heads) // 2   # there and back


def test_strip_test_from_the_settings(env, monkeypatch):
    call = lambda on: env.client.post("/touch/api/admin/strip_test", json={"on": on})
    assert call(True).status_code == 403                                    # with the PIN only
    monkeypatch.setattr(env.state.admin_auth, "is_admin", lambda s: True)
    env.state.admin_auth.set_first_pin("4826")
    assert call("x").status_code == 400
    env.post(effect="olas")
    assert call(True).get_json()["seconds"] == amb.TEST_SECONDS and amb.ambient.running() == amb.TEST
    assert "prueba" not in env.client.get("/touch").data.decode()
    assert call(False).status_code == 200 and amb.ambient.running() is None
    monkeypatch.setattr(amb, "TEST_SECONDS", 0.1)
    call(True)
    _until(lambda: amb.ambient.running() is None)
    assert not any(env.strip.shown[-1])                                     # ends by itself, dark
    env.state.learning.is_started_midi = True
    assert call(True).get_json()["error"] == "busy"


def test_the_greeting_goes_right_and_back_through_every_colour():
    frames = [amb.sweep(k / 200, COUNT) for k in range(200)]
    assert all(0 <= c <= 255.01 for f in frames for p in f for c in p)
    heads = [max(range(COUNT), key=lambda i: sum(f[i])) for f in frames if any(map(any, f))]
    assert heads[0] < 15 and heads[-1] < 15 and max(heads) > COUNT - 15
    for half in (frames[:100], frames[100:]):
        assert all(max(max(f[i]) for f in half) > 150 for i in range(COUNT))         # every LED lights
        for r, g, b in amb.RAINBOW:                                                  # and every colour shows
            assert any(abs(p[0] - r) + abs(p[1] - g) + abs(p[2] - b) < 40 for f in half for p in f)


def test_the_greeting_ends_dark_and_gives_way(env, monkeypatch):
    monkeypatch.setattr(amb, "SWEEP_SECONDS", 0.3)
    menu = types.SimpleNamespace(is_animation_running=False, is_idle_animation_running=False)
    amb.startup_sweep(env.state.ledstrip, env.state.ledsettings, menu)
    assert any(map(any, env.strip.shown)) and not any(env.strip.shown[-1])
    menu.is_animation_running = True
    shown = len(env.strip.shown)
    amb.startup_sweep(env.state.ledstrip, env.state.ledsettings, menu)
    assert len(env.strip.shown) == shown
