"""Admin PIN, lockout and idle-expiring admin session for the touch UI."""
import json
import os
import tempfile
import threading
import time
import uuid
from typing import Callable, Optional

from werkzeug.security import check_password_hash, generate_password_hash

SESSION_SECONDS = 600
MAX_FAILURES = 5
LOCKOUT_SECONDS = 60
PIN_MIN_LEN = 4
PIN_MAX_LEN = 8
# Changes on every start of the program. An admin session carries the id of the server
# that granted it, so a restart (or a reboot) always asks for the PIN again.
SERVER_ID = uuid.uuid4().hex[:12]


def _valid_pin_format(pin) -> bool:
    return (isinstance(pin, str) and pin.isascii() and pin.isdigit()
            and PIN_MIN_LEN <= len(pin) <= PIN_MAX_LEN)


def load_or_create_secret_key(path: str) -> bytes:
    """Return the persisted Flask secret key, creating it if missing."""
    try:
        with open(path, "rb") as f:
            key = f.read()
        if len(key) >= 32:
            return key
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    key = os.urandom(32)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(key)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return key


class AdminAuth:
    def __init__(self, data_dir: str, clock: Callable[[], float] = time.time,
                 server_id: Optional[str] = None):
        self.server_id = server_id or SERVER_ID
        self._dir = str(data_dir)
        self._path = os.path.join(self._dir, "admin.json")
        self._clock = clock
        self._lock = threading.Lock()
        self._failures = 0
        self._locked_until = 0.0

    # --- storage -------------------------------------------------------
    def _read_hash(self) -> Optional[str]:
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                h = json.load(f).get("pin_hash")
            return h if isinstance(h, str) and h else None
        except (FileNotFoundError, ValueError, AttributeError):
            return None

    def _write_hash(self, pin_hash: str) -> None:
        os.makedirs(self._dir, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self._dir, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"pin_hash": pin_hash}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self._path)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise

    # --- PIN -----------------------------------------------------------
    def is_pin_set(self) -> bool:
        return self._read_hash() is not None

    def locked_seconds(self) -> int:
        """Remaining lockout seconds, 0 when not locked."""
        with self._lock:
            remaining = self._locked_until - self._clock()
        return int(remaining) + (1 if remaining % 1 else 0) if remaining > 0 else 0

    def set_pin(self, new_pin: str, current_pin: Optional[str] = None) -> None:
        if not _valid_pin_format(new_pin):
            raise ValueError("invalid_pin")
        if self.is_pin_set():
            if current_pin is None or not self.check_pin(current_pin):
                raise PermissionError("wrong_pin")
        self._write_hash(generate_password_hash(new_pin))

    def set_first_pin(self, pin: str) -> None:
        """Atomically create the first PIN; also clears any in-memory lockout."""
        with self._lock:
            if self._read_hash() is not None:
                raise PermissionError("pin_already_set")
            if not _valid_pin_format(pin):
                raise ValueError("invalid_pin")
            self._write_hash(generate_password_hash(pin))
            self._failures = 0
            self._locked_until = 0.0

    def check_pin(self, pin: str) -> bool:
        with self._lock:
            now = self._clock()
            if now < self._locked_until:
                raise PermissionError("locked")
            pin_hash = self._read_hash()
            if pin_hash is None:
                return False
            if isinstance(pin, str) and check_password_hash(pin_hash, pin):
                self._failures = 0
                return True
            self._failures += 1
            if self._failures >= MAX_FAILURES:
                self._failures = 0
                self._locked_until = now + LOCKOUT_SECONDS
            return False

    # --- session -------------------------------------------------------
    def grant_session(self, session) -> None:
        session["admin_until"] = self._clock() + SESSION_SECONDS
        session["admin_server"] = self.server_id

    def login(self, session, pin: str) -> bool:
        if not self.check_pin(pin):
            return False
        self.grant_session(session)
        return True

    def is_admin(self, session) -> bool:
        if session.get("admin_server") != self.server_id:
            return False  # granted by an earlier run of the program
        until = session.get("admin_until")
        if not isinstance(until, (int, float)) or isinstance(until, bool):
            return False
        now = self._clock()
        if until > now:
            session["admin_until"] = now + SESSION_SECONDS
            return True
        return False

    def logout(self, session) -> None:
        session.pop("admin_until", None)
        session.pop("admin_server", None)
