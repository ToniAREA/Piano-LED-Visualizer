"""scripts/build_songs.py: deployable Songs folder from the local MIDI library."""
import json
import os
import unicodedata

import mido
import pytest

import touch_harness  # noqa: F401  (puts the repository root on sys.path)
from lib.song_catalog import GENRES, load_catalog
from scripts import build_songs


def _mid(path, note=60):
    mid = mido.MidiFile(type=1, ticks_per_beat=480)
    track = mido.MidiTrack([mido.Message("note_on", note=note, velocity=80, time=0),
                            mido.Message("note_off", note=note, velocity=0, time=480)])
    mid.tracks.append(track)
    mid.save(str(path))


def _lib_entry(name, style="Folk", **extra):
    entry = {"filename": name, "title": name[:-4], "composer": "Anon", "style": style,
             "source": "Mutopia Project", "license": "CC0", "hands": 2, "level": 2,
             "duration_s": 30.6}
    entry.update(extra)
    return entry


def _course_entry(name, lesson):
    return {"file": name, "title": f"Lección {lesson}", "composer": "Curso Piano LED",
            "genre": "Tradicional e infantil", "level": 1, "hands": 1, "duration": 60,
            "section": "curso", "lesson": lesson, "source": "Generado", "license": "Uso doméstico"}


@pytest.fixture
def library(tmp_path):
    lib = tmp_path / "lib"
    (lib / "accepted").mkdir(parents=True)
    (lib / "course").mkdir()
    songs = [_lib_entry("a.mid", "Baroque"), _lib_entry("b.mid", "Jazz"),
             _lib_entry("c.mid", "Weird"), _lib_entry("gone.mid", "Folk")]
    for name in ("a.mid", "b.mid", "c.mid"):
        _mid(lib / "accepted" / name)
    (lib / "catalog.json").write_text(json.dumps({"songs": songs}), encoding="utf-8")
    course = [_course_entry("L1.mid", 1), _course_entry("L2.mid", 2)]
    for e in course:
        _mid(lib / "course" / e["file"])
    (lib / "course" / "course.json").write_text(json.dumps(course), encoding="utf-8")
    return lib


def _catalog(out):
    return json.loads((out / "catalog.json").read_text(encoding="utf-8"))["songs"]


def test_build_copies_and_catalogs(library, tmp_path):
    out = tmp_path / "out"
    report = build_songs.build(str(library), str(out))
    assert report["copied"] == 5
    assert sorted(p.name for p in out.glob("*.mid")) == ["L1.mid", "L2.mid", "a.mid", "b.mid", "c.mid"]
    songs = _catalog(out)
    assert [s["file"] for s in songs][:2] == ["L1.mid", "L2.mid"]  # curso first
    a = next(s for s in songs if s["file"] == "a.mid")
    assert (a["section"], a["level"], a["hands"], a["duration"]) == ("repertorio", 2, 2, 31)
    assert len(load_catalog(str(out))) == 5  # the real loader accepts every entry


def test_genre_mapping(library, tmp_path):
    out = tmp_path / "out"
    report = build_songs.build(str(library), str(out))
    genres = {s["file"]: s["genre"] for s in _catalog(out)}
    assert genres["a.mid"] == "Clásica" and genres["b.mid"] == "Actualidad y pop"
    assert genres["c.mid"] == "Sin clasificar"
    assert {"file": "c.mid", "style": "Weird"} in report["unknown_styles"]
    assert set(genres.values()) <= set(GENRES)
    for style, genre in {"Technique": "Clásica", "Song": "Tradicional e infantil",
                         "Popular / Dance": "Actualidad y pop", "Modern": "Clásica"}.items():
        assert build_songs.STYLE_TO_GENRE[style] == genre


def test_missing_file_skipped_and_reported(library, tmp_path):
    out = tmp_path / "out"
    report = build_songs.build(str(library), str(out))
    assert {"file": "gone.mid", "reason": "midi missing"} in report["skipped"]
    assert "gone.mid" not in [s["file"] for s in _catalog(out)]


def test_idempotent_second_run(library, tmp_path):
    out = tmp_path / "out"
    build_songs.build(str(library), str(out))
    first = (out / "catalog.json").read_bytes()
    files = sorted(os.listdir(out))
    build_songs.build(str(library), str(out))
    assert (out / "catalog.json").read_bytes() == first
    assert sorted(os.listdir(out)) == files


def test_stale_removed_only_from_manifest(library, tmp_path):
    out = tmp_path / "out"
    build_songs.build(str(library), str(out))
    (out / "mine.mid").write_bytes(b"x")
    (out / "notes.txt").write_text("keep")
    (library / "accepted" / "b.mid").unlink()
    report = build_songs.build(str(library), str(out))
    assert not (out / "b.mid").exists() and "b.mid" in report["removed"]
    assert (out / "mine.mid").exists() and (out / "notes.txt").exists()
    assert (out / "a.mid").exists()


def test_overrides_applied(library, tmp_path):
    out = tmp_path / "out"
    ov = {"c.mid": {"genre": "Dibujos y películas", "title": "Cambiado", "level": 4}, "zz.mid": {"level": 1}}
    report = build_songs.build(str(library), str(out), ov)
    c = next(s for s in _catalog(out) if s["file"] == "c.mid")
    assert (c["genre"], c["title"], c["level"]) == ("Dibujos y películas", "Cambiado", 4)
    assert report["unused_overrides"] == ["zz.mid"]


def test_long_text_truncated_and_reported(library, tmp_path):
    data = json.loads((library / "catalog.json").read_text(encoding="utf-8"))
    data["songs"][0]["composer"] = "x" * 300
    data["songs"][1]["license"] = "  "
    (library / "catalog.json").write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "out"
    report = build_songs.build(str(library), str(out))
    songs = {s["file"]: s for s in _catalog(out)}
    assert len(songs["a.mid"]["composer"]) == 200 and songs["b.mid"]["license"] is None
    assert report["truncated"][0]["field"] == "composer" and report["nulled"][0]["field"] == "license"


def test_nfd_names_become_nfc(tmp_path):
    lib = tmp_path / "lib"
    (lib / "accepted").mkdir(parents=True)
    (lib / "course").mkdir()
    nfd = unicodedata.normalize("NFD", "Lección 01 - alegría.mid")
    nfc = unicodedata.normalize("NFC", nfd)
    assert nfd != nfc
    _mid(lib / "course" / nfd)
    _mid(lib / "accepted" / nfd)
    (lib / "course" / "course.json").write_text(json.dumps([_course_entry(nfd, 1)]), encoding="utf-8")
    (lib / "catalog.json").write_text(json.dumps({"songs": [_lib_entry(nfd.replace("01", "02"))]}),
                                      encoding="utf-8")
    _mid(lib / "accepted" / nfd.replace("01", "02"))
    out = tmp_path / "out"
    build_songs.build(str(lib), str(out))
    files = [s["file"] for s in _catalog(out)]
    assert len(files) == 2
    assert all(unicodedata.is_normalized("NFC", f) for f in files)
    assert all(unicodedata.is_normalized("NFC", n) for n in os.listdir(out))
    assert nfc in files and load_catalog(str(out))[0]["genre"] == "Tradicional e infantil"


def test_main_exit_code(library, tmp_path, capsys):
    out = tmp_path / "out"
    assert build_songs.main(["--library", str(library), "--out", str(out)]) == 0
    assert json.loads(capsys.readouterr().out)["copied"] == 5


def test_out_of_range_override_reported(library, tmp_path):
    out = tmp_path / "out"
    report = build_songs.build(str(library), str(out), {"c.mid": {"level": 9}})
    c = next(s for s in _catalog(out) if s["file"] == "c.mid")
    assert c["level"] is None
    assert {"file": "c.mid", "field": "level", "reason": "out of range"} in report["nulled"]


def test_scripts_run_as_files_and_modules(library, tmp_path):
    import subprocess
    import sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ, PLV_DATA_DIR=str(tmp_path / "data"))
    for args in (["scripts/build_songs.py"], ["-m", "scripts.build_songs"],
                 ["scripts/course/generate_course.py"], ["-m", "scripts.course.generate_course"]):
        done = subprocess.run([sys.executable, *args, "--help"], cwd=root, env=env,
                              capture_output=True, text=True)
        assert done.returncode == 0, (args, done.stderr)
    for args in (["scripts/build_songs.py"], ["-m", "scripts.build_songs"]):
        out = tmp_path / ("out_" + str(len(args)))
        done = subprocess.run([sys.executable, *args, "--library", str(library), "--out", str(out)],
                              cwd=root, env=env, capture_output=True, text=True)
        assert done.returncode == 0, (args, done.stderr)
        assert (out / "catalog.json").exists()
    course_out = tmp_path / "course_out"
    done = subprocess.run([sys.executable, "scripts/course/generate_course.py", "--out", str(course_out)],
                          cwd=root, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert (course_out / "course.json").exists()


def test_build_creates_engine_cache_dir(library, tmp_path):
    # The engine (lib/learnmidi.py) writes its parsed copy of each song to Songs/cache/
    # and fails to load a song when that folder is missing.
    out = tmp_path / "out"
    build_songs.build(str(library), str(out))
    assert (out / "cache").is_dir()
