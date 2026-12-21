"""Song files and catalog entries managed from the touch admin area.

Every name a client sends goes through ``safe_song_path``: a bare file name whose real
path stays inside the songs folder. Writes (uploads, catalog.json) go to a temporary
file in the same folder and are moved into place with ``os.replace``.
"""
import json
import os
import tempfile
import threading
import unicodedata

from lib.log_setup import logger
from lib.song_catalog import CATALOG_FILE, GENRES, MAX_CATALOG_BYTES, SECTIONS, _build, _is_int

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MIDI_HEADER = b"MThd"
SHEET_EXTS = (".musicxml", ".xml", ".mxl", ".abc")
_MAX_NAME_BYTES = 240  # leaves room for "cache/<name>.p" within the usual 255-byte limit
# The original web UI puts song names in JS strings and URLs ("#&%+" break a query
# string), and "_#" marks the variants it hides from the song lists.
_UPLOAD_FORBIDDEN = set("'\"<>`#&%+")
_MAX_TEXT = 200

_lock = threading.Lock()  # one writer at a time for uploads and catalog.json


class SongAdminError(Exception):
    """Refused song operation; ``code`` is the API error code."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def songs_root(config) -> str:
    """Real path of the songs folder for a Flask config (``PLV_SONGS_DIR``, default ``Songs``)."""
    return os.path.realpath(config.get("PLV_SONGS_DIR", "Songs"))


def safe_song_path(songs_dir: str, name: str, exts=None) -> str:
    """Real path of ``name`` inside ``songs_dir``; raises SongAdminError("invalid_song").

    ``name`` must be a bare file name (no ``/``, ``\\``, NUL, no leading ``.``) whose real
    path, symlinks resolved, is directly inside the folder. With ``exts`` its extension
    (case-insensitive) must be one of them. The file need not exist."""
    if not isinstance(name, str) or not name or name.startswith(".") \
            or any(c in name for c in ("/", "\\", "\0")) or os.path.isabs(name):
        raise SongAdminError("invalid_song")
    if exts is not None and not name.lower().endswith(tuple(exts)):
        raise SongAdminError("invalid_song")
    root = os.path.realpath(songs_dir)
    path = os.path.realpath(os.path.join(root, name))
    if os.path.dirname(path) != root:
        raise SongAdminError("invalid_song")
    return path


def _write_atomic(directory, final_path, data: bytes):
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".song-admin-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), 0o644)  # mkstemp creates 0600
            os.fsync(f.fileno())
        os.replace(tmp, final_path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    try:  # make the rename itself durable
        dir_fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass


def _nfc_fold(name):
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", name).casefold())


def save_upload(songs_dir: str, name: str, data: bytes) -> str:
    """Store an uploaded MIDI file as ``name`` (NFC-normalised); returns the stored name.
    Never overwrites, and refuses a name that differs from an existing one only in case
    or Unicode normalisation."""
    if not isinstance(name, str):
        raise SongAdminError("invalid_song")
    name = unicodedata.normalize("NFC", name)
    if "_#" in name or any(c in _UPLOAD_FORBIDDEN or ord(c) < 32 for c in name):
        raise SongAdminError("bad_name")  # a name the adult can fix by renaming the file
    if len(name.encode("utf-8", "surrogatepass")) > _MAX_NAME_BYTES:
        raise SongAdminError("invalid_song")
    path = safe_song_path(songs_dir, name)
    if not name.lower().endswith(".mid"):
        raise SongAdminError("not_midi")
    if len(data) > MAX_UPLOAD_BYTES:
        raise SongAdminError("too_large")
    if data[:4] != MIDI_HEADER:
        raise SongAdminError("not_midi")
    root = os.path.dirname(path)
    with _lock:
        folded = _nfc_fold(name)
        try:
            taken = any(_nfc_fold(n) == folded for n in os.listdir(root))
        except OSError:
            taken = False
        if taken or os.path.lexists(path):
            raise SongAdminError("exists")
        _write_atomic(root, path, data)
    logger.info("song_admin: uploaded %s (%d bytes)", name, len(data))
    return name


def _remove(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def delete_song(songs_dir: str, name: str) -> None:
    """Remove a song: the .mid, its sheet-music siblings, its cache file and catalog entry."""
    path = safe_song_path(songs_dir, name, (".mid",))
    if not os.path.isfile(path):
        raise SongAdminError("not_found")
    root = os.path.dirname(path)
    # The entry itself goes: a symlink inside the folder is removed, not its target.
    os.remove(os.path.join(root, name))
    stem = os.path.splitext(name)[0]
    for ext in SHEET_EXTS:
        try:
            sibling = safe_song_path(root, stem + ext)
        except SongAdminError:
            continue  # e.g. a symlink pointing out of the folder: left alone
        if os.path.isfile(sibling):
            _remove(os.path.join(root, stem + ext))
    cache_dir = os.path.realpath(os.path.join(root, "cache"))
    cache = os.path.realpath(os.path.join(cache_dir, name + ".p"))
    if os.path.dirname(cache) == cache_dir and os.path.isfile(cache):
        _remove(cache)
    _remove_entry(root, name)
    logger.info("song_admin: deleted %s", name)


# --- catalog.json -----------------------------------------------------------------
def _read_raw(root):
    """The catalog.json document ({"version": 1, "songs": [...]}); a new one when absent.

    A file that exists but cannot be used raises catalog_error rather than being
    replaced, so hand edits are never lost."""
    path = os.path.join(root, CATALOG_FILE)
    if not os.path.lexists(path):
        return {"version": 1, "songs": []}
    try:
        if os.path.getsize(path) > MAX_CATALOG_BYTES:
            raise ValueError("too large")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        logger.warning("song_admin: cannot read %s: %s", path, exc)
        raise SongAdminError("catalog_error")
    if not isinstance(data, dict) or not isinstance(data.get("songs"), list):
        raise SongAdminError("catalog_error")
    return data


def _write_raw(root, data):
    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
    if len(payload) > MAX_CATALOG_BYTES:
        raise SongAdminError("catalog_error")
    _write_atomic(root, os.path.join(root, CATALOG_FILE), payload)


def _remove_entry(root, name):
    with _lock:
        if not os.path.lexists(os.path.join(root, CATALOG_FILE)):
            return
        try:
            data = _read_raw(root)
        except SongAdminError:
            logger.warning("song_admin: catalog.json unreadable; entry for %s left in place", name)
            return
        songs = [e for e in data["songs"] if not (isinstance(e, dict) and e.get("file") == name)]
        if len(songs) != len(data["songs"]):
            data["songs"] = songs
            try:
                _write_raw(root, data)
            except (OSError, SongAdminError) as exc:
                # The song file is already gone; load_catalog drops the stale entry.
                logger.warning("song_admin: cannot update catalog.json for %s: %s", name, exc)


def remove_entry(songs_dir: str, name: str) -> None:
    """Drop the catalog entry of a song (best effort, like delete_song)."""
    _remove_entry(os.path.realpath(songs_dir), name)


def rename_entry(songs_dir: str, old: str, new: str) -> None:
    """Move the catalog entry of a renamed song to its new name, keeping its fields.
    A stale entry already under the new name is replaced. Best effort: an unreadable
    or unwritable catalog is logged and left as it is."""
    root = os.path.realpath(songs_dir)
    with _lock:
        if not os.path.lexists(os.path.join(root, CATALOG_FILE)):
            return
        try:
            data = _read_raw(root)
        except SongAdminError:
            logger.warning("song_admin: catalog.json unreadable; entry for %s not renamed", old)
            return
        if not any(isinstance(e, dict) and e.get("file") == old for e in data["songs"]):
            return
        songs = [e for e in data["songs"] if not (isinstance(e, dict) and e.get("file") == new)]
        for e in songs:
            if isinstance(e, dict) and e.get("file") == old:
                e["file"] = new
        data["songs"] = songs
        try:
            _write_raw(root, data)
        except (OSError, SongAdminError) as exc:
            logger.warning("song_admin: cannot update catalog.json for %s: %s", old, exc)


def _optional_text(v):
    if v is None:
        return None
    if not isinstance(v, str) or len(v.strip()) > _MAX_TEXT:
        raise SongAdminError("invalid_field")
    return v.strip() or None


def _title(v):
    if not isinstance(v, str) or not 0 < len(v.strip()) <= _MAX_TEXT:
        raise SongAdminError("invalid_field")
    return v.strip()


def _choice(options):
    def check(v):
        if v not in options:
            raise SongAdminError("invalid_field")
        return v
    return check


def _int_range(lo, hi, values=None):
    def check(v):
        if v is None:
            return None
        if not _is_int(v) or not lo <= v <= hi or (values is not None and v not in values):
            raise SongAdminError("invalid_field")
        return v
    return check


_FIELDS = {
    "title": _title,
    "composer": _optional_text,
    "genre": _choice(GENRES),
    "level": _int_range(1, 5),
    "hands": _int_range(1, 2, (1, 2)),
    "section": _choice(SECTIONS),
    "lesson": _int_range(1, 9999),
}


def update_entry(songs_dir: str, name: str, fields: dict) -> dict:
    """Set catalog fields of a song; returns the song as load_catalog builds it.

    A null value removes the key (the catalog default applies). Other keys of the
    entry, and other entries, are kept as they are."""
    path = safe_song_path(songs_dir, name, (".mid",))
    if not isinstance(fields, dict):
        raise SongAdminError("invalid_field")
    clean = {}
    for key, value in fields.items():
        if key not in _FIELDS:
            raise SongAdminError("invalid_field")
        clean[key] = _FIELDS[key](value)
    if not os.path.isfile(path):
        raise SongAdminError("not_found")
    root = os.path.dirname(path)
    with _lock:
        data = _read_raw(root)
        entry = next((e for e in data["songs"] if isinstance(e, dict) and e.get("file") == name), None)
        if entry is None:
            entry = {"file": name}
            data["songs"].append(entry)
        for key, value in clean.items():
            if value is None:
                entry.pop(key, None)
            else:
                entry[key] = value
        _write_raw(root, data)
    return _build(name, entry)
