"""Beginner course generator: 24 graded lessons written as 3-track MIDI files."""
import json
import os

import mido
import pytest

import touch_harness  # noqa: F401  (puts the repository root on sys.path)
from lib.song_catalog import GENRES, load_catalog
from lib.song_notes import extract_notes
from scripts.course import generate_course
from scripts.course.lessons import LESSONS

TONIC = {"C": 0, "G": 7, "F": 5, "Am": 9}


def _events(part):
    """(pitches, beats) for every event of a hand; rests give an empty tuple."""
    out = []
    for pitch, beats in part:
        if pitch is None:
            out.append(((), beats))
        elif isinstance(pitch, tuple):
            out.append((pitch, beats))
        else:
            out.append(((pitch,), beats))
    return out


def _pitches(part):
    return [p for pitches, _ in _events(part) for p in pitches]


def _beats(part):
    return sum(beats for _, beats in part)


@pytest.fixture(scope="module")
def course_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("course")
    assert generate_course.main(["--out", str(out)]) == 0
    return out


def _file(course_dir, lesson):
    return os.path.join(course_dir, generate_course.lesson_file_name(lesson))


def test_24_lessons_numbered_and_blocks():
    assert [lesson["n"] for lesson in LESSONS] == list(range(1, 25))
    for lesson in LESSONS:
        assert lesson["block"] == (lesson["n"] - 1) // 4 + 1
        assert lesson["title"] and isinstance(lesson["title"], str)
        assert lesson["level"] in (1, 2, 3)
        assert lesson["hands"] in (1, 2)
        assert lesson["key"] in TONIC
        assert lesson["meter"] in ((4, 4), (3, 4))
    assert len({lesson["title"] for lesson in LESSONS}) == 24


def test_lesson_ranges_and_tempo():
    for lesson in LESSONS:
        n = lesson["n"]
        assert 60 <= lesson["tempo"] <= 80, n
        right, left = _pitches(lesson["right"]), _pitches(lesson["left"])
        assert right, n
        assert all(60 <= p <= 84 for p in right), n
        assert all(48 <= p <= 67 for p in left), n
        assert (lesson["hands"] == 2) == bool(left), n


def test_lesson_shape_is_graded():
    """Both hands last the same whole number of bars (8-32), about 30-90 s, end on the
    tonic; whole and half notes only in lessons 1-2, no eighths before block 4."""
    for lesson in LESSONS:
        n = lesson["n"]
        bar = lesson["meter"][0]
        total = _beats(lesson["right"])
        assert _beats(lesson["left"]) == total or not lesson["left"], n
        assert total % bar == 0, n
        assert 8 <= total / bar <= 32, n
        assert 30 <= total * 60 / lesson["tempo"] <= 90, n
        for part in (lesson["right"], lesson["left"]):
            sounding = [pitches for pitches, _ in _events(part) if pitches]
            if sounding:
                assert min(sounding[-1]) % 12 == TONIC[lesson["key"]], n
        lengths = [beats for part in (lesson["right"], lesson["left"])
                   for pitches, beats in _events(part) if pitches]
        if n <= 2:
            assert min(lengths) >= 2, n
        if lesson["block"] < 4:
            assert min(lengths) >= 1, n


def test_written_midi_structure(course_dir):
    for lesson in LESSONS:
        mid = mido.MidiFile(_file(course_dir, lesson))
        assert mid.type == 1
        assert mid.ticks_per_beat == 480
        assert len(mid.tracks) == 3
        assert [t.name for t in mid.tracks[1:]] == ["Derecha", "Izquierda"]
        meta = {msg.type: msg for msg in mid.tracks[0] if msg.is_meta}
        assert {"set_tempo", "time_signature", "key_signature", "track_name"} <= set(meta)
        assert round(mido.tempo2bpm(meta["set_tempo"].tempo)) == lesson["tempo"]
        assert (meta["time_signature"].numerator,
                meta["time_signature"].denominator) == lesson["meter"]
        assert meta["key_signature"].key == lesson["key"]
        for track in mid.tracks:
            for msg in track:
                if msg.type == "program_change":
                    assert msg.program == 0
                assert getattr(msg, "channel", 0) != 9  # no drums
        if lesson["hands"] == 1:
            assert [m.type for m in mid.tracks[2] if not m.is_meta] == []


def test_hands_map_through_song_notes(course_dir):
    for lesson in LESSONS:
        notes = extract_notes(_file(course_dir, lesson))["notes"]
        right = sorted(n["n"] for n in notes if n["h"] == "R")
        left = sorted(n["n"] for n in notes if n["h"] == "L")
        assert len(right) + len(left) == len(notes), lesson["n"]
        assert right == sorted(_pitches(lesson["right"])), lesson["n"]
        assert left == sorted(_pitches(lesson["left"])), lesson["n"]
        if lesson["hands"] == 1:
            assert not left, lesson["n"]


def test_course_json_matches_catalog_format(course_dir, tmp_path):
    with open(os.path.join(course_dir, "course.json"), encoding="utf-8") as f:
        entries = json.load(f)
    assert len(entries) == 24
    songs_dir = tmp_path / "Songs"
    songs_dir.mkdir()
    for entry in entries:
        assert entry["genre"] in GENRES
        os.link(os.path.join(course_dir, entry["file"]), songs_dir / entry["file"])
    (songs_dir / "catalog.json").write_text(
        json.dumps({"version": 1, "songs": entries}, ensure_ascii=False), encoding="utf-8")
    songs = load_catalog(str(songs_dir))
    assert [s["lesson"] for s in songs] == list(range(1, 25))
    for song, lesson in zip(songs, LESSONS):
        assert song["section"] == "curso"
        assert song["title"] == f"Lección {lesson['n']} · {lesson['title']}"
        assert song["genre"] == "Tradicional e infantil"
        assert song["composer"] == "Curso Piano LED"
        assert song["source"] == "Generado"
        assert song["license"] == "Uso doméstico"
        assert (song["level"], song["hands"]) == (lesson["level"], lesson["hands"])
        assert abs(song["duration"] - extract_notes(str(songs_dir / song["file"]))["duration"]) <= 1


def test_write_lesson_single_file(tmp_path):
    path = tmp_path / "uno.mid"
    generate_course.write_lesson(LESSONS[0], str(path))
    assert mido.MidiFile(str(path)).length == pytest.approx(
        _beats(LESSONS[0]["right"]) * 60 / LESSONS[0]["tempo"], abs=0.01)


def test_notes_pair_up_with_positive_length(course_dir):
    """Every note_on has a later note_off on the same track and channel; none is zero-length."""
    for lesson in LESSONS:
        mid = mido.MidiFile(_file(course_dir, lesson))
        for track in mid.tracks:
            tick, open_at = 0, {}
            for msg in track:
                tick += msg.time
                if msg.type == "note_on" and msg.velocity > 0:
                    key = (msg.channel, msg.note)
                    assert key not in open_at, (lesson["n"], track.name, msg)
                    open_at[key] = tick
                elif msg.type in ("note_on", "note_off"):
                    start = open_at.pop((msg.channel, msg.note), None)
                    assert start is not None, (lesson["n"], track.name, msg)
                    assert tick > start, (lesson["n"], track.name, msg)
            assert not open_at, (lesson["n"], track.name, open_at)


@pytest.mark.parametrize("n, first_eight", [
    (21, [60, 60, 67, 67, 69, 69, 67, 65]),  # Estrellita: C C G G A A G F
    (22, [67, 69, 71, 67, 67, 69, 71, 67]),  # Martinillo in G: G A B G G A B G
    (23, [64, 64, 65, 67, 67, 65, 64, 62]),  # Oda a la alegría: E E F G G F E D
    (24, [74, 67, 69, 71, 72, 74, 67, 67]),  # Minueto en Sol: D G A B C D G G
])
def test_public_domain_melodies_start_right(course_dir, n, first_eight):
    lesson = LESSONS[n - 1]
    notes = extract_notes(_file(course_dir, lesson))["notes"]
    assert [x["n"] for x in notes if x["h"] == "R"][:8] == first_eight
