"""Song catalog: ``Songs/catalog.json`` merged with the ``.mid`` files actually present.

The JSON file is optional and edited by hand, so nothing in it may break the catalog:
an unreadable file is ignored, an entry whose file is missing is dropped, and an
invalid field value is logged and replaced by its default (``None`` for optional
fields). Every ``.mid`` in the folder is listed, with or without an entry.
"""
import json
import os
import unicodedata

from lib.log_setup import logger

CATALOG_FILE = "catalog.json"
UNCLASSIFIED = "Sin clasificar"
GENRES = ("Tradicional e infantil", "Clásica", "Navidad", "Misterio", "Dibujos y películas",
          "Actualidad y pop", UNCLASSIFIED)
SECTIONS = ("curso", "repertorio")
_TEXT_FIELDS = ("composer", "source", "license")
_MAX_TEXT = 200
MAX_CATALOG_BYTES = 2 * 1024 * 1024


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _list_mids(songs_dir):
    try:
        names = os.listdir(songs_dir)
    except OSError:
        return []
    # Same rule as ProfileManager._list_song_files: .mid files, without "_#" variants.
    return [n for n in names if n.lower().endswith(".mid") and "_#" not in n
            and os.path.isfile(os.path.join(songs_dir, n))]


def _default_title(file_name):
    return " ".join(os.path.splitext(file_name)[0].replace("_", " ").split())


def _read_entries(songs_dir):
    """{file: raw entry dict} from catalog.json; {} when absent or unusable."""
    path = os.path.join(songs_dir, CATALOG_FILE)
    if not os.path.isfile(path):
        return {}
    try:
        size = os.path.getsize(path)
    except OSError:
        size = 0
    if size > MAX_CATALOG_BYTES:
        logger.warning("catalog.json: %s is %d bytes (limit %d); ignored", path, size, MAX_CATALOG_BYTES)
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        logger.warning("catalog.json: cannot read %s: %s", path, exc)
        return {}
    songs = data.get("songs") if isinstance(data, dict) else None
    if not isinstance(songs, list):
        logger.warning("catalog.json: expected {\"version\": 1, \"songs\": [...]} in %s", path)
        return {}
    entries = {}
    for i, entry in enumerate(songs):
        if not isinstance(entry, dict) or not isinstance(entry.get("file"), str):
            logger.warning("catalog.json: entry %d has no \"file\"; ignored", i)
            continue
        if entry["file"] in entries:
            logger.warning("catalog.json: %s listed twice; the first entry wins", entry["file"])
            continue
        entries[entry["file"]] = entry
    return entries


def _field(entry, key, valid, default=None):
    """entry[key] when valid(value), else default (logging when a value was given)."""
    if key not in entry or entry[key] is None:
        return default
    value = entry[key]
    if isinstance(value, str):
        value = value.strip()
    if valid(value):
        return value
    logger.warning("catalog.json: invalid %s %r for %s; ignored", key, entry[key], entry["file"])
    return default


def _text(value):
    return isinstance(value, str) and 0 < len(value) <= _MAX_TEXT


def _build(file_name, entry):
    title = _field(entry, "title", _text, _default_title(file_name))
    song = {
        "file": file_name,
        "title": title,
        "composer": None,
        "genre": _field(entry, "genre", lambda v: v in GENRES, UNCLASSIFIED),
        "level": _field(entry, "level", lambda v: _is_int(v) and 1 <= v <= 5),
        "hands": _field(entry, "hands", lambda v: _is_int(v) and v in (1, 2)),
        "duration": _field(entry, "duration", lambda v: _is_int(v) and 0 < v <= 24 * 3600),
        "section": _field(entry, "section", lambda v: v in SECTIONS, "repertorio"),
        "lesson": _field(entry, "lesson", lambda v: _is_int(v) and 1 <= v <= 9999),
        "source": None,
        "license": None,
    }
    for key in _TEXT_FIELDS:
        song[key] = _field(entry, key, _text)
    return song


def _fold(text):
    """Lower-case, accent-free text for ordering ("Álamo" sorts with "alamo")."""
    decomposed = unicodedata.normalize("NFD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def sort_key(song):
    """Order: section as in SECTIONS (curso first), lesson, level, title; missing numbers last."""
    def last(n):
        return (n is None, n or 0)
    return (SECTIONS.index(song["section"]), last(song["lesson"]), last(song["level"]),
            _fold(song["title"]), song["file"])


def load_catalog(songs_dir: str) -> list:
    """Every playable .mid in songs_dir with its catalog metadata, sorted by sort_key."""
    entries = _read_entries(songs_dir)
    songs = [_build(name, entries.get(name, {"file": name})) for name in _list_mids(songs_dir)]
    songs.sort(key=sort_key)
    return songs
