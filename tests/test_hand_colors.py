import threading

import pytest

from touch_harness import make_client, make_learning_stub


@pytest.fixture
def env(tmp_path):
    client, st = make_client(str(tmp_path))
    st.songs = tmp_path / "Songs"
    st.songs.mkdir(exist_ok=True)
    return client, st


def _login(client, st, pin="1234"):
    st.admin_auth.set_pin(pin)
    with client.session_transaction() as s:
        assert st.admin_auth.login(s, pin)


def _song(st, name):
    (st.songs / name).write_bytes(b"MThd")


def _row(st, pid, song):
    return st.profile_manager.get_learning_settings(pid, song)


def test_defaults_are_5_and_0(env):
    _, st = env
    pid = st.profile_manager.create_profile("Ana")
    assert st.profile_manager.get_hand_colors(pid) == {"lh": 5, "rh": 0}


def test_set_updates_all_rows_and_future_songs(env):
    _, st = env
    pm = st.profile_manager
    pid = pm.create_profile("Ana")
    _song(st, "a.mid"); _song(st, "b.mid")
    pm.ensure_song_entries(pid)
    pm.set_hand_colors(pid, 2, 6)
    _song(st, "c.mid")
    pm.ensure_song_entries(pid)
    for s in ("a.mid", "b.mid", "c.mid"):
        r = _row(st, pid, s)
        assert (r["lh_color"], r["rh_color"]) == (2, 6)
    pm.update_learning_setting(pid, "d.mid", "tempo", 80)
    assert _row(st, pid, "d.mid")["lh_color"] == 2


def test_invalid_color_rejected(env):
    client, st = env
    _login(client, st)
    pid = st.profile_manager.create_profile("Ana")
    for bad in (8, -1, "x"):
        r = client.post("/touch/api/admin/hand_colors", json={"profile_id": pid, "lh": bad, "rh": 0})
        assert r.status_code == 400 and r.get_json()["error"] == "invalid_color"
    r = client.post("/touch/api/admin/hand_colors", json={"profile_id": 999, "lh": 1, "rh": 2})
    assert r.status_code == 404 and r.get_json()["error"] == "not_found"


def test_route_requires_admin(env):
    client, st = env
    pid = st.profile_manager.create_profile("Ana")
    assert client.get("/touch/api/admin/hand_colors").status_code == 403
    r = client.post("/touch/api/admin/hand_colors", json={"profile_id": pid, "lh": 1, "rh": 2})
    assert r.status_code == 403
    assert st.profile_manager.get_hand_colors(pid) == {"lh": 5, "rh": 0}


def test_route_lists_profiles_with_colors(env):
    client, st = env
    _login(client, st)
    pid = st.profile_manager.create_profile("Ana")
    r = client.post("/touch/api/admin/hand_colors", json={"profile_id": pid, "lh": 3, "rh": 4})
    assert r.get_json() == {"success": True}
    body = client.get("/touch/api/admin/hand_colors").get_json()
    assert body["success"] and len(body["palette"]) == 8 and all(len(c) == 3 for c in body["palette"])
    p = body["profiles"][0]
    assert (p["id"], p["name"], p["lh"], p["rh"]) == (pid, "Ana", 3, 4) and p["avatar"]


def test_current_profile_change_clears_loaded_midi(env):
    client, st = env
    _login(client, st)
    pid = st.profile_manager.create_profile("Ana")
    other = st.profile_manager.create_profile("Beto")
    ev = threading.Event(); ev.set()
    st.learning = make_learning_stub(is_loaded_midi=ev)
    st.current_profile_id = other
    client.post("/touch/api/admin/hand_colors", json={"profile_id": pid, "lh": 1, "rh": 2})
    assert ev.is_set()
    st.current_profile_id = pid
    client.post("/touch/api/admin/hand_colors", json={"profile_id": pid, "lh": 1, "rh": 2})
    assert not ev.is_set()


def test_post_one_hand_keeps_the_other(env):
    client, st = env
    _login(client, st)
    pid = st.profile_manager.create_profile("Ana")
    r = client.post("/touch/api/admin/hand_colors", json={"profile_id": pid, "lh": 2})
    assert r.status_code == 200
    assert st.profile_manager.get_hand_colors(pid) == {"lh": 2, "rh": 0}
    r = client.post("/touch/api/admin/hand_colors", json={"profile_id": pid, "rh": 6})
    assert r.status_code == 200
    assert st.profile_manager.get_hand_colors(pid) == {"lh": 2, "rh": 6}
    r = client.post("/touch/api/admin/hand_colors", json={"profile_id": pid, "lh": 1, "rh": 3})
    assert r.status_code == 200
    assert st.profile_manager.get_hand_colors(pid) == {"lh": 1, "rh": 3}


def test_post_needs_at_least_one_hand(env):
    client, st = env
    _login(client, st)
    pid = st.profile_manager.create_profile("Ana")
    r = client.post("/touch/api/admin/hand_colors", json={"profile_id": pid})
    assert r.status_code == 400 and r.get_json()["error"] == "bad_request"
    r = client.post("/touch/api/admin/hand_colors", json={"profile_id": pid, "rh": 9})
    assert r.status_code == 400 and r.get_json()["error"] == "invalid_color"
    assert st.profile_manager.get_hand_colors(pid) == {"lh": 5, "rh": 0}
