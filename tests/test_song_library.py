"""scripts/library: own arrangements and the adaptation of downloaded scores."""
import json
import os

import mido
import pytest

import touch_harness  # noqa: F401  (puts the repository root on sys.path)
from lib.song_catalog import GENRES, load_catalog
from lib.song_notes import extract_notes
from scripts import build_songs
from scripts.library import generate_library as gen
from scripts.library.arranger import accompany, melody
from scripts.library.mutopia import PIECES


@pytest.fixture(scope="module")
def own(tmp_path_factory):
    out = tmp_path_factory.mktemp("extra_lib") / "extra"
    out.mkdir()
    assert gen.main(["--out", str(out), "--only-own"]) == 0
    return out, json.loads((out / "extra.json").read_text(encoding="utf-8"))


def test_own_songs_have_both_hands_and_valid_cards(own):
    out, entries = own
    assert len({e["file"] for e in entries}) == len(entries) >= 50
    assert {"Navidad", "Misterio"} <= {e["genre"] for e in entries} <= set(GENRES)
    assert {e["level"] for e in entries} >= {1, 2, 3}
    for entry in entries:
        data = extract_notes(str(out / entry["file"]))
        assert {n["h"] for n in data["notes"]} == {"R", "L"}, entry["file"]
        assert all(21 <= n["n"] <= 108 for n in data["notes"]), entry["file"]
        assert entry["duration"] == round(data["duration"]) or abs(entry["duration"] - data["duration"]) < 2


def test_hands_never_share_a_key(own):
    out, entries = own
    for entry in entries:
        notes = extract_notes(str(out / entry["file"]))["notes"]
        left = [n for n in notes if n["h"] == "L"]
        for r in (n for n in notes if n["h"] == "R"):
            assert not any(l["n"] == r["n"] and l["t"] < r["t"] + r["d"] - .01 and r["t"] < l["t"] + l["d"] - .01
                           for l in left), (entry["file"], r)


def test_build_adds_the_extra_library(own, tmp_path):
    out, entries = own
    deploy = tmp_path / "root" / "Songs"
    report = build_songs.build(str(out.parent), str(deploy))
    assert report["copied"] == len(entries) and not report["skipped"] and not report["nulled"]
    songs = load_catalog(str(deploy.parent)) or load_catalog(str(deploy))
    assert {s["genre"] for s in songs} >= {"Navidad", "Misterio"}


def test_chords_must_match_the_melody():
    right = melody("C4:4 | E4:4", (4, 4))
    with pytest.raises(ValueError):
        accompany("C", right, (4, 4), "bass")
    assert accompany("C | G7", right, (4, 4), "bass") == [(48, 4.0), (43, 4.0)]


def test_mutopia_list_is_free_and_well_formed():
    names = [gen.file_name(p[3], p[4]) for p in PIECES]
    assert len(set(names)) == len(names)
    for piece in PIECES:
        assert piece[1].startswith("https://www.mutopiaproject.org/")
        assert 1 <= piece[5] <= 5 and piece[6] in GENRES
        assert piece[9] == "Dominio público" or piece[9].startswith("CC BY")


def test_downloaded_score_keeps_every_note_and_gets_hands(tmp_path):
    source = mido.MidiFile(type=1, ticks_per_beat=384)
    for pitch in (48, 72):  # the low staff first: the hands go by pitch, not by order
        source.tracks.append(mido.MidiTrack([
            mido.Message("note_on", note=pitch, velocity=70, time=0),
            mido.Message("note_off", note=pitch, velocity=0, time=384)]))
    source.save(str(tmp_path / "7.mid"))
    piece = (7, "https://www.mutopiaproject.org/x.mid", None, "Prueba", "Ana Autora", 2, "Clásica", 3, None, "Dominio público")
    entry = gen.write_piece(piece, str(tmp_path), str(tmp_path))
    data = extract_notes(os.path.join(str(tmp_path), entry["file"]))
    assert [(n["n"], n["h"]) for n in data["notes"]] == [(48, "L"), (72, "R")]
    assert entry["file"] == "Autora - Prueba.mid" and entry["duration"] == 3


def test_tempo_changes_survive_the_single_tempo_engine():
    slow, fast = (mido.MetaMessage("set_tempo", tempo=t) for t in (2000000, 500000))
    hands = ([[0, 480, 72, 80], [480, 4800, 74, 80]], [[0, 480, 48, 80]])
    moved, meta = gen.single_tempo(hands, [(0, slow), (480, fast)], 480)
    assert [(at, m.tempo) for at, m in meta] == [(0, 500000)]
    assert moved[0] == [[0, 1920, 72, 80], [1920, 6240, 74, 80]]  # 2 s, then 4.5 s
    same = [(0, fast)]
    assert gen.single_tempo(hands, same, 480) == (hands, same)
