import pytest

from touch_harness import make_client


@pytest.fixture
def env(tmp_path):
    return make_client(str(tmp_path))


def _admin(client, pin="1234"):
    r = client.post("/touch/api/admin/first_pin", json={"pin": pin})
    assert r.status_code == 200
    return r


def test_first_pin_then_create_and_delete_profile(env):
    client, state = env
    status = client.get("/touch/api/admin/status").get_json()
    assert status.pop("server_id")  # Phase 3: lets the system page see a restart
    assert status == {"success": True, "pin_set": False, "is_admin": False, "locked_seconds": 0}
    _admin(client)
    assert client.get("/touch/api/admin/status").get_json()["is_admin"] is True
    r = client.post("/touch/api/admin/profiles", json={"name": "Ana"})
    assert r.status_code == 200
    p = r.get_json()["profile"]
    assert p["name"] == "Ana" and p["theme"] in state.profile_manager.THEMES
    assert p["avatar"] in state.profile_manager.AVATARS
    listing = client.get("/touch/api/profiles").get_json()
    assert listing["success"] and [x["id"] for x in listing["profiles"]] == [p["id"]]
    assert listing["current_profile_id"] is None
    r = client.post(f"/touch/api/admin/profiles/{p['id']}/rename", json={"name": "Ana B"})
    assert r.status_code == 200
    assert client.post("/touch/api/admin/profiles", json={"name": "ana b"}).get_json()["error"] == "duplicate"
    assert client.post("/touch/api/admin/profiles", json={"name": "  "}).get_json()["error"] == "empty"
    assert client.post("/touch/api/admin/profiles", json={"name": "x" * 99}).get_json()["error"] == "too_long"
    assert client.post("/touch/api/admin/profiles", data="nope").status_code == 400
    assert client.post(f"/touch/api/admin/profiles/{p['id']}/delete").status_code == 200
    assert client.get("/touch/api/profiles").get_json()["profiles"] == []
    assert client.post(f"/touch/api/admin/profiles/{p['id']}/delete").status_code == 404
    assert client.post("/touch/api/admin/profiles/999/rename", json={"name": "Z"}).status_code == 404


def test_create_profile_requires_admin(env):
    client, state = env
    r = client.post("/touch/api/admin/profiles", json={"name": "Ana"})
    assert r.status_code == 403 and r.get_json()["error"] == "pin_not_set"
    state.admin_auth.set_pin("1234")
    r = client.post("/touch/api/admin/profiles", json={"name": "Ana"})
    assert r.status_code == 403 and r.get_json()["error"] == "admin_required"
    assert state.profile_manager.get_profiles() == []
    assert client.post("/touch/api/admin/change_pin", json={"current": "1234", "new": "5678"}).status_code == 403


def test_prefs_only_for_current_profile(env):
    client, state = env
    pid = state.profile_manager.create_profile("Ana")
    other = state.profile_manager.create_profile("Beto")
    before = state.profile_manager.get_prefs(other)
    r = client.post("/touch/api/me/prefs", json={"theme": "bosque"})
    assert r.status_code == 400 and r.get_json() == {"success": False, "error": "no_profile"}
    assert client.get("/touch/api/me/favorites").status_code == 400
    assert client.post("/touch/api/select", json={"profile_id": 999}).status_code == 404
    assert client.post("/touch/api/select", json={"profile_id": "x"}).status_code == 400
    assert client.post("/touch/api/select", json={"profile_id": pid}).status_code == 200
    assert client.get("/touch/api/profiles").get_json()["current_profile_id"] == pid
    r = client.post("/touch/api/me/prefs", json={"theme": "bosque", "avatar": "corchea"})
    assert r.status_code == 200
    assert state.profile_manager.get_prefs(pid) == {"theme": "bosque", "avatar": "corchea", "note_names": True}
    assert state.profile_manager.get_prefs(other) == before
    assert client.post("/touch/api/me/prefs", json={"theme": "rojo"}).get_json()["error"] == "invalid_theme"
    assert client.post("/touch/api/me/prefs", json={"avatar": "x"}).get_json()["error"] == "invalid_avatar"
    assert client.post("/touch/api/me/prefs", data="x").status_code == 400
    r = client.post("/touch/api/me/favorites", json={"song_name": "a.mid", "favorite": True})
    assert r.status_code == 200
    assert client.get("/touch/api/me/favorites").get_json()["favorites"] == ["a.mid"]
    assert state.profile_manager.get_favorites(other) == []
    client.post("/touch/api/me/favorites", json={"song_name": "a.mid", "favorite": False})
    assert client.get("/touch/api/me/favorites").get_json()["favorites"] == []
    assert client.post("/touch/api/me/favorites", json={"song_name": " ", "favorite": True}).get_json()["error"] == "empty"
    # stale current profile is treated as no profile
    state.profile_manager.delete_profile(pid)
    r = client.post("/touch/api/me/prefs", json={"theme": "bosque"})
    assert r.status_code == 400 and r.get_json()["error"] == "no_profile"
    assert state.current_profile_id is None


def test_delete_current_profile_clears_selection(env):
    client, state = env
    pid = state.profile_manager.create_profile("Ana")
    client.post("/touch/api/select", json={"profile_id": pid})
    _admin(client)
    assert client.post(f"/touch/api/admin/profiles/{pid}/delete").status_code == 200
    assert state.current_profile_id is None
    assert client.get("/touch/api/profiles").get_json()["current_profile_id"] is None


def test_login_wrong_pin_401_then_locked_429(env):
    client, state = env
    state.admin_auth.set_pin("1234")
    for _ in range(5):
        r = client.post("/touch/api/admin/login", json={"pin": "0000"})
        assert r.status_code == 401 and r.get_json()["error"] == "wrong_pin"
    r = client.post("/touch/api/admin/login", json={"pin": "1234"})
    assert r.status_code == 429
    body = r.get_json()
    assert body["error"] == "locked" and body["locked_seconds"] > 0
    assert client.get("/touch/api/admin/status").get_json()["locked_seconds"] > 0


def test_login_logout_and_change_pin(env):
    client, state = env
    state.admin_auth.set_pin("1234")
    assert client.post("/touch/api/admin/login", json={"pin": "1234"}).status_code == 200
    r = client.post("/touch/api/admin/change_pin", json={"current": "9999", "new": "5678"})
    assert r.status_code == 401 and r.get_json()["error"] == "wrong_pin"
    r = client.post("/touch/api/admin/change_pin", json={"current": "1234", "new": "12"})
    assert r.status_code == 400 and r.get_json()["error"] == "invalid_pin"
    assert client.post("/touch/api/admin/change_pin", json={"current": "1234", "new": "5678"}).status_code == 200
    assert state.admin_auth.check_pin("5678")
    assert client.post("/touch/api/admin/logout").status_code == 200
    assert client.get("/touch/api/admin/status").get_json()["is_admin"] is False


def test_first_pin_refused_when_set(env):
    client, state = env
    state.admin_auth.set_pin("1234")
    r = client.post("/touch/api/admin/first_pin", json={"pin": "5678"})
    assert r.status_code == 403 and r.get_json()["error"] == "pin_already_set"
    assert state.admin_auth.check_pin("1234")
    assert client.get("/touch/api/admin/status").get_json()["is_admin"] is False


def test_first_pin_invalid_format(env):
    client, state = env
    r = client.post("/touch/api/admin/first_pin", json={"pin": "12"})
    assert r.status_code == 400 and r.get_json()["error"] == "invalid_pin"
    assert not state.admin_auth.is_pin_set()


def test_first_pin_succeeds_while_locked_and_grants_session(env):
    client, state = env
    import os
    state.admin_auth.set_pin("1234")
    for _ in range(5):
        state.admin_auth.check_pin("0000")
    assert state.admin_auth.locked_seconds() > 0
    os.remove(os.path.join(state.admin_auth._dir, "admin.json"))
    assert client.post("/touch/api/admin/first_pin", json={"pin": "5678"}).status_code == 200
    assert client.get("/touch/api/admin/status").get_json()["is_admin"] is True
    r = client.post("/touch/api/admin/first_pin", json={"pin": "9999"})
    assert r.status_code == 403 and r.get_json()["error"] == "pin_already_set"


def test_profile_page_with_vanished_profile_redirects(env):
    client, state = env
    _admin(client)
    pid = client.post("/touch/api/admin/profiles", json={"name": "Ana"}).get_json()["profile"]["id"]
    client.post("/touch/api/select", json={"profile_id": pid})
    state.profile_manager.get_profiles_with_prefs = lambda: []
    r = client.get("/touch/perfil")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch")


def test_session_cookie_samesite_strict(env):
    from webinterface import webinterface
    assert webinterface.config["SESSION_COOKIE_SAMESITE"] == "Strict"


def test_touch_pages_503_without_admin_auth(env):
    client, state = env
    state.admin_auth = None
    for path in ("/touch", "/touch/perfil", "/touch/canciones", "/touch/admin/usuarios", "/touch/primer-pin"):
        r = client.get(path)
        assert r.status_code == 503, path
        assert "no disponible" in r.get_data(as_text=True)
