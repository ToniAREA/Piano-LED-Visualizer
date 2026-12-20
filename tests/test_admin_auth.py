import touch_harness  # noqa: F401  (puts repo root on sys.path)
import os
import json
import pytest

from lib.admin_auth import AdminAuth, load_or_create_secret_key


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def auth(tmp_path, clock):
    return AdminAuth(data_dir=str(tmp_path), clock=clock)


def test_pin_not_set_initially(auth):
    assert auth.is_pin_set() is False
    assert auth.check_pin("1234") is False
    assert auth.login({}, "1234") is False
    assert auth.locked_seconds() == 0


@pytest.mark.parametrize("bad", ["12a4", "123", "123456789", "", "١٢٣٤", None])
def test_set_pin_rejects_non_digits_and_length(auth, bad):
    with pytest.raises(ValueError, match="invalid_pin"):
        auth.set_pin(bad)
    assert auth.is_pin_set() is False


def test_change_pin_requires_current(auth):
    auth.set_pin("1234")
    assert auth.is_pin_set()
    with pytest.raises(PermissionError, match="wrong_pin"):
        auth.set_pin("5678")
    with pytest.raises(PermissionError, match="wrong_pin"):
        auth.set_pin("5678", current_pin="0000")
    auth.set_pin("5678", current_pin="1234")
    assert auth.check_pin("5678") is True
    assert auth.check_pin("1234") is False


def test_pin_stored_hashed(auth, tmp_path):
    auth.set_pin("424242")
    text = (tmp_path / "admin.json").read_text()
    assert "424242" not in text
    assert "pin_hash" in json.loads(text)
    assert [p.name for p in tmp_path.iterdir()] == ["admin.json"]


def test_lockout_after_five_failures(auth, clock):
    auth.set_pin("1234")
    for _ in range(5):
        assert auth.check_pin("0000") is False
    assert auth.locked_seconds() == 60
    with pytest.raises(PermissionError, match="locked"):
        auth.check_pin("0000")
    with pytest.raises(PermissionError, match="locked"):
        auth.check_pin("1234")  # correct PIN is refused too
    with pytest.raises(PermissionError, match="locked"):
        auth.login({}, "1234")
    clock.t += 61
    assert auth.locked_seconds() == 0
    assert auth.check_pin("1234") is True


def test_correct_pin_resets_failure_counter(auth):
    auth.set_pin("1234")
    for _ in range(4):
        assert auth.check_pin("0000") is False
    assert auth.check_pin("1234") is True
    for _ in range(4):
        assert auth.check_pin("0000") is False  # no lockout yet
    assert auth.locked_seconds() == 0


def test_login_wrong_pin_false_and_session_untouched(auth):
    auth.set_pin("1234")
    s = {}
    assert auth.login(s, "9999") is False
    assert "admin_until" not in s
    assert auth.is_admin(s) is False


def test_session_expires_after_10_min_idle(auth, clock):
    auth.set_pin("1234")
    s = {}
    assert auth.login(s, "1234") is True
    assert s["admin_until"] == clock.t + 600
    clock.t += 599
    assert auth.is_admin(s) is True  # renews
    clock.t += 599
    assert auth.is_admin(s) is True  # still alive thanks to renewal
    clock.t += 601
    assert auth.is_admin(s) is False


def test_logout_and_garbage_session(auth):
    auth.set_pin("1234")
    s = {}
    auth.login(s, "1234")
    auth.logout(s)
    assert auth.is_admin(s) is False
    auth.logout(s)  # idempotent
    assert auth.is_admin({"admin_until": "x"}) is False
    assert auth.is_admin({"admin_until": True}) is False


def test_secret_key_persists(tmp_path):
    p = str(tmp_path / "sub" / "secret_key")
    k1 = load_or_create_secret_key(p)
    k2 = load_or_create_secret_key(p)
    assert len(k1) == 32 and k1 == k2


def test_set_first_pin_clears_lockout_and_rejects_second(tmp_path):
    auth = AdminAuth(str(tmp_path), clock=lambda: 100.0)
    auth.set_pin("1234")
    for _ in range(5):
        auth.check_pin("0000")
    assert auth.locked_seconds() > 0
    os.remove(tmp_path / "admin.json")
    auth.set_first_pin("4321")
    assert auth.locked_seconds() == 0
    assert auth.check_pin("4321")
    with pytest.raises(PermissionError, match="pin_already_set"):
        auth.set_first_pin("9999")
    with pytest.raises(ValueError):
        AdminAuth(str(tmp_path / "other")).set_first_pin("12")
