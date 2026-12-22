"""Build a deployable ``Songs/`` folder (MIDIs + ``catalog.json``) from the local library.

    .venv/bin/python -m scripts.build_songs [--library DIR] [--out DIR] [--overrides FILE.json]

Reads ``<library>/catalog.json`` with ``<library>/accepted/*.mid`` and the generated course
(``<library>/course/*.mid`` + ``course.json``) and the varied library of ``scripts/library``
(``<library>/extra/*.mid`` + ``extra.json``), and writes ``catalog.json`` in the touch catalog
format of ``lib/song_catalog.py``. Nothing is written into the repository: the default output,
``_midi_library/deploy/Songs/``, is git-excluded and is rsynced to the Raspberry Pi by hand.

The build is idempotent. ``.build_manifest.json`` in the output folder records the ``.mid`` files
written, so files that left the sources are removed on the next run and nothing else is touched.
File names are NFC-normalised (macOS tooling may hand out NFD) because the catalog matches
names exactly. ``--overrides`` is a JSON ``{file: {field: value}}`` for manual fixes.
"""
import argparse
import json
import os
import shutil
import sys
import unicodedata

# Run as ``python scripts/build_songs.py`` the repo root is not on sys.path: add it.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.song_admin import _write_atomic
from lib.song_catalog import CATALOG_FILE, GENRES, SECTIONS, UNCLASSIFIED, sort_key

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_LIBRARY = os.path.join(ROOT, "_midi_library")
DEFAULT_OUT = os.path.join(DEFAULT_LIBRARY, "deploy", "Songs")
MANIFEST = ".build_manifest.json"
MAX_TEXT = 200

STYLE_TO_GENRE = {
    "Baroque": "Clásica", "Classical": "Clásica", "Romantic": "Clásica", "Modern": "Clásica",
    "Clásica": "Clásica", "Technique": "Clásica",
    "Christmas": "Navidad", "Navidad": "Navidad", "Misterio": "Misterio",
    "Folk": "Tradicional e infantil", "Song": "Tradicional e infantil",
    "Tradicional e infantil": "Tradicional e infantil",
    "Jazz": "Actualidad y pop", "Popular / Dance": "Actualidad y pop",
}


def _nfc(text):
    return unicodedata.normalize("NFC", text)


def _find_source(directory, name):
    """Path of ``name`` in directory (NFC or NFD spelling on disk), or None."""
    for candidate in (name, unicodedata.normalize("NFD", name)):
        path = os.path.join(directory, candidate)
        if os.path.isfile(path):
            return path
    return None


def _load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _text(entry, key, report, required=False):
    """Valid catalog text (1-200 chars) or None; truncation / nulling is reported."""
    value = entry.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        report["nulled"].append({"file": entry["file"], "field": key, "reason": "not text"})
        return None
    value = value.strip()
    if not value:
        report["nulled"].append({"file": entry["file"], "field": key, "reason": "empty"})
        return None
    if len(value) > MAX_TEXT:
        report["truncated"].append({"file": entry["file"], "field": key, "length": len(value)})
        value = value[:MAX_TEXT - 1].rstrip() + "…"
    return value


def _int_in(value, low, high, entry=None, key=None, report=None):
    """The int when within [low, high], else None. A given but invalid value is reported."""
    if isinstance(value, int) and not isinstance(value, bool) and low <= value <= high:
        return value
    if value is not None and report is not None:
        report["nulled"].append({"file": entry["file"], "field": key, "reason": "out of range"})
    return None


def _song(entry, report):
    """Catalog entry in the lib/song_catalog.py format; invalid values become None."""
    name = entry["file"]
    genre = entry.get("genre")
    section = entry.get("section")
    return {
        "file": name,
        "title": _text(entry, "title", report) or " ".join(os.path.splitext(name)[0].replace("_", " ").split()),
        "composer": _text(entry, "composer", report),
        "genre": genre if genre in GENRES else UNCLASSIFIED,
        "level": _int_in(entry.get("level"), 1, 5, entry, "level", report),
        "hands": _int_in(entry.get("hands"), 1, 2, entry, "hands", report),
        "duration": _int_in(entry.get("duration"), 1, 24 * 3600, entry, "duration", report),
        "section": section if section in SECTIONS else "repertorio",
        "lesson": _int_in(entry.get("lesson"), 1, 9999, entry, "lesson", report),
        "source": _text(entry, "source", report),
        "license": _text(entry, "license", report),
    }


def _library_entry(raw, name):
    style = raw.get("style")
    duration = raw.get("duration_s")
    return {
        "file": name,
        "title": raw.get("title"),
        "composer": raw.get("composer"),
        "genre": STYLE_TO_GENRE.get(style, UNCLASSIFIED),
        "level": raw.get("level"),
        "hands": raw.get("hands"),
        "duration": round(duration) if isinstance(duration, (int, float)) and not isinstance(duration, bool) else None,
        "section": "repertorio",
        "lesson": None,
        "source": raw.get("source"),
        "license": raw.get("license"),
    }


def _safe_name(name):
    return (isinstance(name, str) and name and name == os.path.basename(name)
            and name.lower().endswith(".mid") and not name.startswith("."))


def build(library_dir: str, out_dir: str, overrides: dict | None = None) -> dict:
    report = {"copied": 0, "skipped": [], "unknown_styles": [], "truncated": [], "nulled": [],
              "removed": [], "unused_overrides": []}
    overrides = {_nfc(k): v for k, v in (overrides or {}).items() if isinstance(v, dict)}
    used = set()
    sources = []  # (entry dict, source path)
    seen = set()

    def add(entry, directory):
        name = entry.get("file")
        if not _safe_name(name):
            report["skipped"].append({"file": name, "reason": "invalid file name"})
            return
        name = entry["file"] = _nfc(name)
        path = _find_source(directory, name)
        if path is None:
            report["skipped"].append({"file": name, "reason": "midi missing"})
        elif name in seen:
            report["skipped"].append({"file": name, "reason": "duplicate file name"})
        else:
            seen.add(name)
            sources.append((entry, path))

    course = _load_json(os.path.join(library_dir, "course", "course.json"), [])
    for entry in course if isinstance(course, list) else []:
        if isinstance(entry, dict):
            add(dict(entry), os.path.join(library_dir, "course"))
    extra = _load_json(os.path.join(library_dir, "extra", "extra.json"), [])
    for entry in extra if isinstance(extra, list) else []:
        if isinstance(entry, dict):
            add(dict(entry), os.path.join(library_dir, "extra"))
    library = _load_json(os.path.join(library_dir, CATALOG_FILE), {})
    for raw in library.get("songs", []) if isinstance(library, dict) else []:
        name = raw.get("filename") if isinstance(raw, dict) else None
        if not _safe_name(name):
            report["skipped"].append({"file": name, "reason": "invalid file name"})
            continue
        if raw.get("style") not in STYLE_TO_GENRE:
            report["unknown_styles"].append({"file": _nfc(name), "style": raw.get("style")})
        add(_library_entry(raw, _nfc(name)), os.path.join(library_dir, "accepted"))

    os.makedirs(out_dir, exist_ok=True)
    # The engine (lib/learnmidi.py) saves its parsed copy of each song in Songs/cache/ and
    # cannot load a song without that folder; rsync copies it (empty) to the Pi.
    os.makedirs(os.path.join(out_dir, "cache"), exist_ok=True)
    manifest = _load_json(os.path.join(out_dir, MANIFEST), {})
    previous = [n for n in manifest.get("files", []) if _safe_name(n)] if isinstance(manifest, dict) else []

    songs = []
    for entry, path in sources:
        name = entry["file"]
        if name in overrides:
            used.add(name)
            entry.update({k: v for k, v in overrides[name].items() if k != "file"})
        shutil.copyfile(path, os.path.join(out_dir, name))
        report["copied"] += 1
        songs.append(_song(entry, report))
    report["unused_overrides"] = sorted(set(overrides) - used)

    for name in previous:  # only files this script wrote earlier
        if name not in seen:
            try:
                os.remove(os.path.join(out_dir, name))
                report["removed"].append(name)
            except FileNotFoundError:
                pass

    songs.sort(key=sort_key)
    payload = (json.dumps({"version": 1, "songs": songs}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _write_atomic(out_dir, os.path.join(out_dir, CATALOG_FILE), payload)
    _write_atomic(out_dir, os.path.join(out_dir, MANIFEST),
                  (json.dumps({"files": sorted(seen)}, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    report["totals"] = {}
    for song in songs:
        key = f'{song["section"]}/{song["genre"]}'
        report["totals"][key] = report["totals"].get(key, 0) + 1
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build the deployable Songs folder.")
    parser.add_argument("--library", default=DEFAULT_LIBRARY)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--overrides", help='JSON {"file.mid": {"field": value}}')
    args = parser.parse_args(argv)
    overrides = None
    if args.overrides:
        overrides = _load_json(args.overrides)
        if not isinstance(overrides, dict):
            print(f"No se puede leer {args.overrides}", file=sys.stderr)
            return 2
    report = build(args.library, args.out, overrides)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
