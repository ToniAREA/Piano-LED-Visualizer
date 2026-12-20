import pytest

from touch_harness import make_client
from webinterface import admin_guard


@pytest.fixture
def env(tmp_path):
    return make_client(str(tmp_path))


def _login(client, app_state, pin="1234"):
    app_state.admin_auth.set_pin(pin)
    with client.session_transaction() as s:
        assert app_state.admin_auth.login(s, pin)


@pytest.mark.parametrize("name", sorted(admin_guard.OPEN_SETTINGS))
def test_open_learning_settings_pass_without_pin(name):
    assert admin_guard.is_request_allowed("GET", "/api/change_setting", {"setting_name": name})
    assert admin_guard.is_request_allowed("GET", "/api/change_setting/", {"setting_name": name})


EXPECTED_OPEN_SETTINGS = {
    "learning_load_song", "start_learning_song", "stop_learning_song", "change_practice",
    "change_tempo", "change_hands", "change_mute_hand", "learning_start_point",
    "learning_end_point", "set_current_time_as_start_point", "set_current_time_as_end_point",
    "change_wrong_notes", "change_future_notes", "change_learning_loop", "number_of_mistakes",
    "change_left_led_active", "change_right_led_active", "start_midi_play", "stop_midi_play",
    "songs_per_page", "sort_by", "download_song", "download_sheet_music",
}
EXPECTED_OPEN_ROUTES = (
    {("GET", "/api/" + n) for n in (
        "get_homepage_data", "get_led_power", "get_system_time", "get_settings",
        "get_learning_status", "get_songs", "get_song_list_setting", "get_profiles",
        "get_highscores", "get_current_profile", "get_recording_status",
        "get_colormap_gradients", "get_local_address", "get_sequences", "get_steps_list",
        "get_sequence_setting", "get_idle_animation_settings", "get_timezones", "get_ports",
        "presets", "get_practice_backup_list", "get_practice_backup")}
    | {("POST", "/api/" + n) for n in (
        "set_current_profile", "update_highscore", "set_practice_active",
        "clear_websocket_midi_queue", "save_practice_backup")}
)


def test_allowlists_are_exact():
    assert len(EXPECTED_OPEN_SETTINGS) == 23
    assert admin_guard.OPEN_SETTINGS == EXPECTED_OPEN_SETTINGS
    assert admin_guard.OPEN_ROUTES == EXPECTED_OPEN_ROUTES
    assert (("GET", "/api/update_visualizer") not in admin_guard.OPEN_ROUTES)  # status-only special case


def test_update_visualizer_status_is_open():
    assert admin_guard.is_request_allowed("GET", "/api/update_visualizer", {"action": "status"})
    assert admin_guard.is_request_allowed("GET", "/api/update_visualizer/", {"action": "status"})


def test_update_visualizer_other_actions_blocked(env):
    for args in ({}, {"action": "update"}, {"action": "restart"}, {"action": "Status"}):
        assert not admin_guard.is_request_allowed("GET", "/api/update_visualizer", args)
    assert not admin_guard.is_request_allowed("POST", "/api/update_visualizer", {"action": "status"})
    client, app_state = env
    app_state.admin_auth.set_pin("1234")
    r = client.get("/api/update_visualizer?action=update")
    assert r.status_code == 403 and r.get_json()["error"] == "admin_required"


def test_other_settings_not_allowed():
    for n in ("led_color", "brightness", "remove_song", "connect_to_wifi", "restart_rpi", "update_rpi", None):
        args = {} if n is None else {"setting_name": n}
        assert not admin_guard.is_request_allowed("GET", "/api/change_setting", args)


def test_admin_routes_blocked_without_session(env):
    client, app_state = env
    app_state.admin_auth.set_pin("1234")
    for n in ("led_color", "brightness", "remove_song", "connect_to_wifi", "restart_rpi", "update_rpi"):
        r = client.get(f"/api/change_setting?setting_name={n}")
        assert r.status_code == 403, n
        assert r.get_json() == {"success": False, "error": "admin_required"}
    for path in ("/upload", "/api/delete_profile", "/api/create_profile"):
        assert client.post(path).status_code == 403, path
    assert client.get("/api/start_animation").status_code == 403
    assert client.post("/api/presets").status_code == 403


def test_pin_not_set_error(env):
    client, _ = env
    r = client.get("/api/change_setting?setting_name=led_color")
    assert r.status_code == 403
    assert r.get_json() == {"success": False, "error": "pin_not_set"}


def test_fail_closed_without_admin_auth(env):
    client, app_state = env
    app_state.admin_auth = None
    r = client.post("/api/delete_profile")
    assert r.status_code == 403
    assert r.get_json()["error"] == "admin_required"


def test_admin_session_allows(env, monkeypatch):
    client, app_state = env
    from webinterface import webinterface
    # The real led_color handler fails without a value (500); that is fine, only 403 matters.
    monkeypatch.setitem(webinterface.config, "PROPAGATE_EXCEPTIONS", False)
    _login(client, app_state)
    assert client.get("/api/change_setting?setting_name=led_color").status_code != 403
    # Unknown routes 404 only once the guard lets the admin through.
    assert client.get("/api/no_such_admin_route").status_code == 404
    assert client.post("/api/no_such_admin_route").status_code == 404


def test_get_routes_open():
    for method, path in EXPECTED_OPEN_ROUTES:
        assert admin_guard.is_request_allowed(method, path, {})
        other = "POST" if method == "GET" else "GET"
        if (other, path) not in EXPECTED_OPEN_ROUTES:
            assert not admin_guard.is_request_allowed(other, path, {})
    assert admin_guard.is_request_allowed("GET", "/api/presets", {})
    assert not admin_guard.is_request_allowed("POST", "/api/presets", {})


def test_exact_path_matching():
    assert not admin_guard.is_request_allowed("GET", "/api/get_settings/extra", {})
    assert not admin_guard.is_request_allowed("GET", "/api/get_settings//", {})
    assert admin_guard.is_request_allowed("GET", "/api/get_settings/", {})


def test_touch_admin_rules_and_untouched_paths():
    for p in ("login", "status", "first_pin", "logout"):
        assert admin_guard.is_request_allowed("POST", f"/touch/api/admin/{p}", {})
    assert not admin_guard.is_request_allowed("POST", "/touch/api/admin/set_pin", {})
    assert admin_guard.is_request_allowed("GET", "/", {})
    assert admin_guard.is_request_allowed("GET", "/upload", {})
    assert admin_guard.is_request_allowed("GET", "/static/x.js", {})
    assert not admin_guard.is_request_allowed("POST", "/upload", {})


def test_get_practice_backup_is_open_get_not_post(env):
    client, app_state = env
    app_state.admin_auth.set_pin("1234")
    assert ("GET", "/api/get_practice_backup") in admin_guard.OPEN_ROUTES
    assert ("POST", "/api/get_practice_backup") not in admin_guard.OPEN_ROUTES
    assert client.get("/api/get_practice_backup").status_code != 403


def test_download_song_rejects_path_traversal(env):
    client, app_state = env
    r = client.get("/api/change_setting?setting_name=download_song&value=../data/admin.json")
    assert r.status_code == 400
    assert r.get_json()["error"] == "invalid_song"
    r = client.get("/api/change_setting?setting_name=download_song&value=../../etc/passwd")
    assert r.status_code == 400
