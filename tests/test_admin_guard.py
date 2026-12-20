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


def test_admin_session_allows(env):
    client, app_state = env
    _login(client, app_state)
    # Unknown routes 404 only once the guard lets the admin through.
    assert client.get("/api/no_such_admin_route").status_code == 404
    assert client.post("/api/no_such_admin_route").status_code == 404


def test_get_routes_open():
    for n in admin_guard._OPEN_GET:
        assert admin_guard.is_request_allowed("GET", "/api/" + n, {})
        assert not admin_guard.is_request_allowed("POST", "/api/" + n, {}) or n in admin_guard._OPEN_POST
    assert admin_guard.is_request_allowed("GET", "/api/presets", {})
    assert not admin_guard.is_request_allowed("POST", "/api/presets", {})
    for n in admin_guard._OPEN_POST:
        assert admin_guard.is_request_allowed("POST", "/api/" + n, {})
        assert not admin_guard.is_request_allowed("GET", "/api/" + n, {}) or n in admin_guard._OPEN_GET


def test_exact_path_matching():
    assert not admin_guard.is_request_allowed("GET", "/api/get_settings/extra", {})
    assert not admin_guard.is_request_allowed("GET", "/api/get_settings//", {})
    assert admin_guard.is_request_allowed("GET", "/api/get_settings/", {})


def test_touch_admin_rules_and_untouched_paths():
    for p in ("login", "status", "first_pin"):
        assert admin_guard.is_request_allowed("POST", f"/touch/api/admin/{p}", {})
    assert not admin_guard.is_request_allowed("POST", "/touch/api/admin/set_pin", {})
    assert admin_guard.is_request_allowed("GET", "/", {})
    assert admin_guard.is_request_allowed("GET", "/upload", {})
    assert admin_guard.is_request_allowed("GET", "/static/x.js", {})
    assert not admin_guard.is_request_allowed("POST", "/upload", {})
