"""Screen brightness: the backlight level and its endpoint, only for the Pi's own screen."""
import pytest

from lib import screen_light
from touch_harness import make_client

URL = "/touch/api/screen"


@pytest.fixture
def light(tmp_path, monkeypatch):
    dev = tmp_path / "backlight" / "10-0045"
    dev.mkdir(parents=True)
    (dev / "brightness").write_text("255\n")
    (dev / "max_brightness").write_text("255\n")
    monkeypatch.setattr(screen_light, "BASE", str(tmp_path / "backlight"))
    return dev / "brightness"


def test_levels(light):
    assert screen_light.get_level() == 100
    for level in (0, 10, 50, 77, 100):
        assert screen_light.set_level(level)
        assert abs(screen_light.get_level() - level) <= 2
    screen_light.set_level(-50)
    assert int(light.read_text()) == 15      # never black


def test_no_backlight(tmp_path, monkeypatch):
    monkeypatch.setattr(screen_light, "BASE", str(tmp_path / "none"))
    assert screen_light.get_level() is None and screen_light.set_level(50) is False


def test_endpoint(light, tmp_path):
    client, _ = make_client(str(tmp_path))
    assert client.post(URL, json={"level": 0}).get_json() == {"success": True, "level": 0}
    assert int(light.read_text()) == 15
    for body in ({}, {"level": "x"}, {"level": True}, {"level": None}):
        assert client.post(URL, json=body).status_code == 400
    far = client.post(URL, json={"level": 100}, environ_overrides={"REMOTE_ADDR": "192.168.1.20"})
    assert far.status_code == 400 and int(light.read_text()) == 15


def test_page_tells_the_level_only_to_the_own_screen(light, tmp_path):
    client, state = make_client(str(tmp_path))
    state.admin_auth.set_first_pin("4826")
    assert b'data-light="100"' in client.get("/touch").data
    assert b'data-light=""' in client.get("/touch", environ_overrides={"REMOTE_ADDR": "192.168.1.20"}).data
