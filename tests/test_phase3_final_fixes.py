"""Phase 3 final review fixes: hand colours vs. the old LED toggle, admin session bound to
the server run, song clean-up shared by both UIs, in-memory zip download, bad_name, and a
contract test that every non-open route is closed after logout."""
import json
import os
import re
import threading

import pytest

from touch_harness import make_client

MIDI = b"MThd\x00\x00\x00\x06\x00\x00\x00\x01\x01\xe0MTrk\x00\x00\x00\x04\x00\xff\x2f\x00"


@pytest.fixture
def env(tmp_path):
    from webinterface import webinterface
    client, st = make_client(str(tmp_path))
    st.songs = tmp_path / "Songs"
    (st.songs / "cache").mkdir(parents=True, exist_ok=True)
    webinterface.config["PLV_SONGS_DIR"] = str(st.songs)
    yield client, st
    webinterface.config.pop("PLV_SONGS_DIR", None)


def _login(client, st, pin="1234"):
    if not st.admin_auth.is_pin_set():
        st.admin_auth.set_pin(pin)
    with client.session_transaction() as s:
        assert st.admin_auth.login(s, pin)


def _song(st, name, data=MIDI):
    (st.songs / name).write_bytes(data)


def _catalog(st):
    return json.loads((st.songs / "catalog.json").read_text(encoding="utf-8"))


def _setting(client, name, value, second=None):
    q = {"setting_name": name, "value": value}
    if second is not None:
        q["second_value"] = second
    return client.get("/api/change_setting", query_string=q)


# --- I1: the old UI's LED toggle never undoes the adult's colours -----------------------
def _load_into_engine(st, pid, song):
    """What learnmidi.load_midi does with the stored row."""
    row = st.profile_manager.get_learning_settings(pid, song)
    lrn = st.learning
    lrn.current_song_name = song
    lrn.hand_colorL, lrn.hand_colorR = row["lh_color"], row["rh_color"]
    lrn.prev_hand_colorL, lrn.prev_hand_colorR = row["prev_lh_color"], row["prev_rh_color"]
    lrn.is_led_activeL, lrn.is_led_activeR = row["lh_active"], row["rh_active"]


@pytest.mark.parametrize("hand", ["left", "right"])
def test_led_toggle_keeps_admin_colour(env, hand):
    client, st = env
    pm = st.profile_manager
    _song(st, "a.mid")
    pid = pm.create_profile("Ana")
    st.current_profile_id = pid
    _login(client, st)
    assert client.post("/touch/api/admin/hand_colors",
                       json={"profile_id": pid, "lh": 2, "rh": 6}).status_code == 200
    client.post("/touch/api/admin/logout")
    key, want = ("lh", 2) if hand == "left" else ("rh", 6)
    setting = "change_%s_led_active" % hand

    _load_into_engine(st, pid, "a.mid")
    # "On" while already on (the old UI sends it), then off and on again: no admin PIN needed.
    for value in ("true", "false", "true"):
        assert _setting(client, setting, value).status_code == 200
    row = pm.get_learning_settings(pid, "a.mid")
    assert row[key + "_color"] == want and row[key + "_active"] == 1


def test_admin_colour_while_hand_off_comes_back_on(env):
    client, st = env
    pm = st.profile_manager
    _song(st, "a.mid")
    pid = pm.create_profile("Ana")
    st.current_profile_id = pid
    _load_into_engine(st, pid, "a.mid")
    assert _setting(client, "change_left_led_active", "false").status_code == 200
    assert pm.get_learning_settings(pid, "a.mid")["lh_color"] == 8

    pm.set_hand_colors(pid, 3, 4)
    row = pm.get_learning_settings(pid, "a.mid")
    assert (row["lh_color"], row["prev_lh_color"]) == (8, 3)  # still off
    assert (row["rh_color"], row["prev_rh_color"]) == (4, 4)

    _load_into_engine(st, pid, "a.mid")
    assert _setting(client, "change_left_led_active", "true").status_code == 200
    assert pm.get_learning_settings(pid, "a.mid")["lh_color"] == 3


def test_new_rows_use_defaults_for_prev(env):
    _, st = env
    pm = st.profile_manager
    pid = pm.create_profile("Ana")
    pm.set_hand_colors(pid, 1, 7)
    _song(st, "a.mid")
    pm.ensure_song_entries(pid)
    pm.update_learning_setting(pid, "b.mid", "tempo", 80)
    for song in ("a.mid", "b.mid"):
        row = pm.get_learning_settings(pid, song)
        assert (row["lh_color"], row["rh_color"], row["prev_lh_color"], row["prev_rh_color"]) == (1, 7, 1, 7)


def test_profile_defaults_cascade_on_profile_delete(env):
    _, st = env
    pm = st.profile_manager
    pid = pm.create_profile("Ana")
    pm.set_hand_colors(pid, 1, 2)
    pm.delete_profile(pid)
    with pm._connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM profile_defaults").fetchone()[0] == 0


# --- I2: an admin session only lives as long as the server run that granted it ----------
def test_session_from_another_server_is_not_admin(tmp_path):
    from lib.admin_auth import AdminAuth
    old = AdminAuth(str(tmp_path), server_id="run-1")
    new = AdminAuth(str(tmp_path), server_id="run-2")
    old.set_pin("1234")
    s = {}
    assert old.login(s, "1234") and old.is_admin(s)
    assert s["admin_server"] == "run-1"
    assert new.is_admin(s) is False
    assert new.is_admin({"admin_until": s["admin_until"]}) is False  # cookie from before the fix
    old.logout(s)
    assert "admin_server" not in s and "admin_until" not in s


def test_restart_asks_for_the_pin_again(env, tmp_path):
    from lib.admin_auth import AdminAuth
    from webinterface.views_touch import _SERVER_ID
    client, st = env
    _login(client, st)
    status = client.get("/touch/api/admin/status").get_json()
    assert status["is_admin"] is True and st.admin_auth.server_id == _SERVER_ID
    # A restart: same data dir and cookie, new server run.
    st.admin_auth = AdminAuth(data_dir=str(tmp_path), server_id="after-restart")
    assert client.get("/touch/api/admin/status").get_json()["is_admin"] is False
    r = client.get("/touch/api/admin/hand_colors")
    assert r.status_code == 403 and r.get_json()["error"] == "admin_required"


def test_first_pin_session_is_bound_too(env):
    client, st = env
    assert client.post("/touch/api/admin/first_pin", json={"pin": "1234"}).status_code == 200
    with client.session_transaction() as s:
        assert s["admin_server"] == st.admin_auth.server_id


def test_every_exit_uses_the_leave_admin_helper():
    with open(os.path.join(os.path.dirname(__file__), "..", "webinterface", "static", "touch", "touch.js"),
              encoding="utf-8") as f:
        js = f.read()
    helper = js[js.index("function leaveAdmin"):]
    helper = helper[:helper.index("\n  }\n")]
    assert '"/touch/api/admin/logout"' in helper and 'window.location.href = "/touch"' in helper
    assert "function adminLogout() { return leaveAdmin(" in js
    system = js[js.index("function adminSystem"):js.index("// ------------------------------------------------------------ songs admin")]
    assert "leaveAdmin(null)" in system and 'window.location.href = "/touch"' not in system
    hub = js[js.index("function adminHub"):js.index("function adminColors")]
    assert "adminLogout()" in hub


# --- I3: way back from the full web --------------------------------------------------
def test_old_ui_has_back_to_touch_button():
    with open(os.path.join(os.path.dirname(__file__), "..", "webinterface", "static", "js", "admin_pin.js"),
              encoding="utf-8") as f:
        js = f.read()
    part = js[js.index("function addTouchButton"):]
    assert "'/touch/api/admin/logout'" in js and "'/touch'" in js
    assert "postJson(LOGOUT_URL" in part and "min-width:64px" in part and "min-height:64px" in part
    assert "Modo t\\u00e1ctil" in part


# --- M1: the open download never writes into Songs/ -------------------------------------
def test_download_song_writes_nothing(env, monkeypatch, tmp_path):
    import io
    import zipfile
    client, st = env
    monkeypatch.chdir(tmp_path)
    _song(st, "rec_main.mid"); _song(st, "rec_#1.mid"); _song(st, "solo.mid")
    before = sorted(os.listdir(st.songs))
    r = _setting(client, "download_song", "rec_main.mid")
    assert r.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r.data)) as z:
        assert sorted(z.namelist()) == ["Songs/rec_#1.mid", "Songs/rec_main.mid"]
    r = _setting(client, "download_song", "solo.mid")
    assert r.status_code == 200 and r.data == MIDI
    assert _setting(client, "download_song", "nada.mid").status_code == 404
    assert sorted(os.listdir(st.songs)) == before
    assert not os.path.exists(tmp_path / "Songs" / "rec_main.zip")


# --- M2: deleting the loaded (idle) song clears the engine's reference ----------------
def test_touch_delete_of_loaded_idle_song_clears_engine(env):
    client, st = env
    _login(client, st)
    pid = st.profile_manager.create_profile("Ana")
    st.current_profile_id = pid
    _song(st, "a.mid")
    st.learning.current_song_name = "a.mid"
    st.learning.song_tracks = [object()]
    st.learning.notes_time = [0.0, 1.0]
    st.learning.is_loaded_midi = {"a.mid": True}
    assert client.post("/touch/api/admin/songs/delete", json={"song": "a.mid"}).status_code == 200
    assert st.learning.current_song_name is None
    assert st.learning.song_tracks == [] and st.learning.notes_time == []
    assert st.learning.is_loaded_midi == {}
    state = client.get("/touch/api/practice/state").get_json()
    assert state["success"] and state["song"] is None and state["pos"] == 0.0
    r = client.get("/touch/practica", query_string={"song": "a.mid"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/canciones")


# --- M3: the old UI's remove / rename do the same clean-up ----------------------------
def test_old_remove_song_cleans_catalog_rows_and_engine(env):
    client, st = env
    _login(client, st)
    pm = st.profile_manager
    _song(st, "a.mid"); _song(st, "b.mid")
    (st.songs / "catalog.json").write_text(json.dumps({"version": 1, "songs": [
        {"file": "a.mid", "title": "A"}, {"file": "b.mid", "title": "B"}]}), encoding="utf-8")
    pid = pm.create_profile("Ana")
    pm.ensure_song_entries(pid)
    pm.update_highscore(pid, "a.mid", 50)
    pm.set_favorite(pid, "a.mid", True)
    st.learning.is_loaded_midi = {"a.mid": True}
    assert _setting(client, "remove_song", "a.mid").get_json()["success"] is True
    assert [s["file"] for s in _catalog(st)["songs"]] == ["b.mid"]
    assert "a.mid" not in pm.get_highscores(pid) and pm.get_favorites(pid) == []
    with pm._connect() as conn:
        assert [r[0] for r in conn.execute("SELECT song_name FROM learning_settings")] == ["b.mid"]
    assert st.learning.is_loaded_midi == {}
    r = _setting(client, "remove_song", "a.mid")
    assert r.status_code == 404 and r.get_json()["error"] == "not_found"


def test_old_remove_song_refuses_song_in_use(env):
    client, st = env
    _login(client, st)
    _song(st, "a.mid"); _song(st, "rec_main.mid"); _song(st, "rec_#1.mid")
    stop = threading.Event()
    worker = threading.Thread(target=stop.wait)
    worker.start()
    try:
        st.learning.t = worker
        for current, value in (("a.mid", "a.mid"), ("rec_#1.mid", "rec_main.mid")):
            st.learning.current_song_name = current
            r = _setting(client, "remove_song", value)
            assert r.status_code == 409 and r.get_json()["error"] == "song_in_use", value
    finally:
        stop.set()
        worker.join()
    assert sorted(os.listdir(st.songs)) == ["a.mid", "cache", "rec_#1.mid", "rec_main.mid"]
    st.learning.current_song_name = "a.mid"
    assert _setting(client, "remove_song", "a.mid").get_json()["success"] is True
    assert st.learning.current_song_name is None


def test_old_change_song_name_moves_catalog_and_rows(env):
    client, st = env
    _login(client, st)
    pm = st.profile_manager
    _song(st, "a.mid"); _song(st, "c.mid")
    (st.songs / "catalog.json").write_text(json.dumps({"version": 1, "songs": [
        {"file": "a.mid", "title": "Mi canción", "level": 2, "custom": "x"},
        {"file": "b.mid", "title": "Vieja"}, {"file": "c.mid", "title": "C"}]}), encoding="utf-8")
    pid = pm.create_profile("Ana")
    pm.ensure_song_entries(pid)
    pm.update_highscore(pid, "a.mid", 70)
    pm.update_learning_setting(pid, "a.mid", "tempo", 60)
    pm.update_highscore(pid, "b.mid", 5)  # stale rows under the new name are replaced
    pm.set_favorite(pid, "a.mid", True)
    st.learning.is_loaded_midi = {"a.mid": True}
    st.learning.current_song_name = "a.mid"

    assert _setting(client, "change_song_name", "a.mid", "b.mid").get_json()["success"] is True
    songs = _catalog(st)["songs"]
    assert [s["file"] for s in songs] == ["b.mid", "c.mid"]
    assert songs[0] == {"file": "b.mid", "title": "Mi canción", "level": 2, "custom": "x"}
    scores = pm.get_highscores(pid)
    assert scores["b.mid"] == 70 and "a.mid" not in scores
    assert pm.get_learning_settings(pid, "b.mid")["tempo"] == 60
    assert pm.get_favorites(pid) == ["b.mid"]
    assert st.learning.is_loaded_midi == {} and st.learning.current_song_name == "b.mid"


def test_old_change_song_name_group_moves_each_file(env):
    client, st = env
    _login(client, st)
    pm = st.profile_manager
    _song(st, "rec_main.mid"); _song(st, "rec_#1.mid")
    pid = pm.create_profile("Ana")
    pm.set_favorite(pid, "rec_main.mid", True)
    assert _setting(client, "change_song_name", "rec_main.mid", "zz.mid").get_json()["success"] is True
    assert pm.get_favorites(pid) == ["zz_main.mid"]


# --- M4: dedicated code for a file name the adult must change -------------------------
def test_upload_bad_name_route(env):
    import io
    client, st = env
    _login(client, st)
    r = client.post("/touch/api/admin/songs/upload", data={"file": (io.BytesIO(MIDI), "a&b.mid")},
                    content_type="multipart/form-data")
    assert r.status_code == 400 and r.get_json()["error"] == "bad_name"
    r = client.post("/touch/api/admin/songs/upload", data={"file": (io.BytesIO(MIDI), ".x.mid")},
                    content_type="multipart/form-data")
    assert r.status_code == 400 and r.get_json()["error"] == "invalid_song"
    assert sorted(os.listdir(st.songs)) == ["cache"]


# --- security contract: after logout, everything not explicitly open is closed --------
# The child's own touch routes (no PIN by design).
_CHILD_OPEN = {
    ("POST", "/touch/api/practice/seek"), ("POST", "/touch/api/practice/section"),  # while playing
    ("POST", "/touch/api/practice/volume"), ("POST", "/touch/api/preview"), ("POST", "/touch/api/ambient"),
    ("POST", "/touch/api/screen"),  # brightness, only from the Pi's own screen
    ("GET", "/touch/api/profiles"), ("POST", "/touch/api/select"), ("POST", "/touch/api/me/prefs"),
    ("GET", "/touch/api/me/favorites"), ("POST", "/touch/api/me/favorites"), ("POST", "/touch/api/me/lesson"),
    ("POST", "/touch/api/me/run"),
    ("GET", "/touch/api/player"), ("POST", "/touch/api/player"), ("GET", "/touch/api/player/songs"),
    ("POST", "/touch/api/playlists"),  # music player
    ("GET", "/touch/api/practice/state"), ("GET", "/touch/api/song_notes"), ("GET", "/touch/api/songs"),
}


def _fill(rule):
    """The rule's path with dummy values for its converters."""
    def dummy(m):
        conv = m.group(1) or ""
        return "1" if conv.startswith(("int", "float")) else "x"
    return re.sub(r"<(?:([a-z]+)(?:\([^)]*\))?:)?[a-zA-Z_]+>", dummy, rule.rule)


def test_everything_not_open_is_403_after_logout(env, monkeypatch):
    from webinterface import webinterface
    from webinterface.admin_guard import OPEN_ROUTES, _UNGUARDED_TOUCH
    client, st = env
    _login(client, st)
    assert client.post("/touch/api/admin/logout").status_code == 200
    # Nothing a stray call reaches may run: the guard must answer before any view.
    for rule in list(webinterface.url_map.iter_rules()):
        if rule.endpoint in webinterface.view_functions:
            monkeypatch.setitem(webinterface.view_functions, rule.endpoint,
                                lambda **kw: pytest.fail("view ran without admin"))
    checked = 0
    for rule in webinterface.url_map.iter_rules():
        if rule.endpoint == "static" or rule.rule.startswith("/static/"):
            continue
        path = _fill(rule)
        for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
            if (method, path) in OPEN_ROUTES or path in _UNGUARDED_TOUCH or (method, path) in _CHILD_OPEN:
                continue
            if method == "GET" and "/api/" not in path:
                continue  # pages: they hold no secrets and act only through the guarded API
            r = client.open(path, method=method)
            assert r.status_code == 403, (method, path, r.status_code)
            checked += 1
    assert checked >= 25
