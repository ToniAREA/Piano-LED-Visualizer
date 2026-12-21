"""Touch admin API for updates from the fork: look, check, install (adult PIN only)."""
import types

import pytest

from touch_harness import make_client


class FakePlatform:
    def __init__(self, start_ok=True):
        self.update_check = {"state": "unknown"}
        self.update_status = {"state": "idle"}
        self.start_ok = start_ok
        self.started = []

    def check_for_update(self):
        self.update_check = {"state": "available", "version": "aaaaaaa", "latest": "bbbbbbb",
                             "commits": 2, "checked_at": 1}
        return self.update_check

    def start_update(self, restart=False):
        self.started.append(restart)
        return self.start_ok


@pytest.fixture
def env(tmp_path):
    client, state = make_client(str(tmp_path))
    state.platform = FakePlatform()
    return client, state


def _admin(client, pin="1234"):
    assert client.post("/touch/api/admin/first_pin", json={"pin": pin}).status_code == 200


def _kid(client):
    client.post("/touch/api/admin/logout")


def test_update_api_needs_admin(env):
    client, state = env
    _admin(client)
    _kid(client)
    assert client.get("/touch/api/admin/update").status_code in (401, 403)
    assert client.post("/touch/api/admin/update/check").status_code in (401, 403)
    assert client.post("/touch/api/admin/update/install").status_code in (401, 403)
    assert state.platform.started == []


def test_update_status(env):
    client, _ = env
    _admin(client)
    body = client.get("/touch/api/admin/update").get_json()
    assert body["success"] and body["supported"]
    assert body["check"]["state"] == "unknown"
    assert body["install"]["state"] == "idle"


def test_update_check(env):
    client, _ = env
    _admin(client)
    body = client.post("/touch/api/admin/update/check").get_json()
    assert body["success"]
    assert body["check"]["state"] == "available" and body["check"]["commits"] == 2


def test_update_install_restarts_after(env):
    client, state = env
    _admin(client)
    r = client.post("/touch/api/admin/update/install")
    assert r.status_code == 200 and r.get_json()["success"]
    assert state.platform.started == [True]


def test_update_install_twice_is_busy(env):
    client, state = env
    state.platform.start_ok = False
    _admin(client)
    r = client.post("/touch/api/admin/update/install")
    assert r.status_code == 409 and r.get_json()["error"] == "busy"


def test_update_unsupported_on_dev_machine(env):
    client, state = env
    state.platform = types.SimpleNamespace()  # like PlatformNull: no update state
    _admin(client)
    body = client.get("/touch/api/admin/update").get_json()
    assert body["success"] and body["supported"] is False
    assert client.post("/touch/api/admin/update/check").status_code == 400
    assert client.post("/touch/api/admin/update/install").status_code == 400
