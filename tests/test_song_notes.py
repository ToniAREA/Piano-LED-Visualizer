import glob
import os
import shutil

import mido
import pytest

from touch_harness import make_client  # also puts the repo root on sys.path
from lib.song_notes import extract_notes  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SONGS = sorted(glob.glob(os.path.join(ROOT, "Songs", "*.mid")))


def _engine_parse(path):
    """Minimal copy of LearnMIDI.load_midi (lib/learnmidi.py ~246-285)."""
    mid = mido.MidiFile(path, clip=True)
    offset = 1 if len(mid.tracks) == 2 else 0  # learnmidi.py: `if len(mid.tracks) == 2`
    for k in range(len(mid.tracks)):
        for msg in mid.tracks[k]:
            if not msg.is_meta and msg.type in ['note_on', 'note_off']:
                msg.channel = k + offset
                if msg.type == 'note_off':
                    msg.velocity = 0
    mido.merge_tracks(mid.tracks)  # song_tracks
    notes_time, nonmeta, t = [], [], 0
    for msg in mid:  # notes_time loop
        if not msg.is_meta:
            t += msg.time
            notes_time.append(t)
            nonmeta.append(msg)
    return nonmeta, notes_time


def test_examples_present():
    assert len(SONGS) == 4


@pytest.mark.parametrize("path", SONGS)
def test_indices_align_with_learnmidi(path):
    nonmeta, notes_time = _engine_parse(path)
    result = extract_notes(path)
    assert result["notes"]
    assert len(result["notes"]) == sum(
        1 for m in nonmeta if m.type == "note_on" and m.velocity > 0)
    for note in result["notes"]:
        msg = nonmeta[note["i"]]
        assert msg.type == "note_on" and msg.velocity > 0 and msg.note == note["n"]
        assert abs(notes_time[note["i"]] - note["t"]) < 1e-6
    keys = [(n["t"], n["n"]) for n in result["notes"]]
    assert keys == sorted(keys)


@pytest.mark.parametrize("path", SONGS)
def test_durations_positive(path):
    result = extract_notes(path)
    assert all(n["d"] > 0 for n in result["notes"])


def _make_midi(path, ntracks):
    mid = mido.MidiFile(ticks_per_beat=480)
    for k in range(ntracks):
        tr = mido.MidiTrack()
        mid.tracks.append(tr)
        tr.append(mido.Message("note_on", note=60 + k, velocity=64, time=0))
        tr.append(mido.Message("note_off", note=60 + k, velocity=0, time=480))
        tr.append(mido.Message("note_on", note=70 + k, velocity=64, time=0))  # never ended
    mid.save(path)


def test_hand_none_for_other_layouts(tmp_path):
    # 1 track -> channel 0 -> no hand
    p = str(tmp_path / "1.mid")
    _make_midi(p, 1)
    res = extract_notes(p)
    assert res["notes"] and all(x["h"] is None for x in res["notes"])
    # 2 tracks -> channels 1, 2
    p = str(tmp_path / "2.mid")
    _make_midi(p, 2)
    res = extract_notes(p)
    assert {x["h"] for x in res["notes"]} == {"R", "L"}
    assert all(x["d"] > 0 for x in res["notes"])
    assert res["time_signature"] == [4, 4] and res["key_sig"] is None
    # 3 tracks (meta track + 2 note tracks) -> channels 1, 2 as the engine
    mid = mido.MidiFile(ticks_per_beat=480)
    mid.tracks.append(mido.MidiTrack([mido.MetaMessage("set_tempo", tempo=500000)]))
    for note in (60, 48):
        mid.tracks.append(mido.MidiTrack([
            mido.Message("note_on", note=note, velocity=64, time=0),
            mido.Message("note_off", note=note, velocity=0, time=480)]))
    p = str(tmp_path / "3.mid")
    mid.save(p)
    hands = {x["n"]: x["h"] for x in extract_notes(p)["notes"]}
    assert hands == {60: "R", 48: "L"}


def test_same_pitch_overlapping_on_two_channels(tmp_path):
    mid = mido.MidiFile(ticks_per_beat=480)
    mid.tracks.append(mido.MidiTrack([
        mido.Message("note_on", note=60, velocity=64, time=0),
        mido.Message("note_off", note=60, velocity=0, time=480)]))
    mid.tracks.append(mido.MidiTrack([
        mido.Message("note_on", note=60, velocity=64, time=240),
        mido.Message("note_off", note=60, velocity=0, time=720)]))
    p = str(tmp_path / "o.mid")
    mid.save(p)
    by_hand = {n["h"]: n for n in extract_notes(p)["notes"]}
    assert by_hand["R"]["t"] == pytest.approx(0) and by_hand["R"]["d"] == pytest.approx(0.5)
    assert by_hand["L"]["t"] == pytest.approx(0.25) and by_hand["L"]["d"] == pytest.approx(0.75)


def test_song_notes_route(tmp_path):
    client, _ = make_client(str(tmp_path))
    song = os.path.basename(SONGS[0])
    r = client.get("/touch/api/song_notes", query_string={"song": song})
    assert r.status_code == 200
    body = r.get_json()
    assert body["success"] and len(body["notes"]) > 0 and body["song"] == song
    for key in ("tempo_us", "ticks_per_beat", "time_signature", "key_sig", "duration"):
        assert key in body


def test_song_notes_unicode_name(tmp_path):
    from webinterface import webinterface
    client, _ = make_client(str(tmp_path))
    songs = tmp_path / "mysongs"
    songs.mkdir()
    shutil.copy(SONGS[0], songs / "Für Élise's.mid")
    webinterface.config["PLV_SONGS_DIR"] = str(songs)
    try:
        r = client.get("/touch/api/song_notes", query_string={"song": "Für Élise's.mid"})
        assert r.status_code == 200 and r.get_json()["notes"]
    finally:
        webinterface.config.pop("PLV_SONGS_DIR", None)


def test_song_notes_rejects_traversal(tmp_path):
    client, _ = make_client(str(tmp_path))
    for bad in ("../config/settings.xml", "/etc/passwd", ""):
        r = client.get("/touch/api/song_notes", query_string={"song": bad})
        assert r.status_code == 400 and r.get_json()["error"] == "invalid_song", bad
    r = client.get("/touch/api/song_notes")
    assert r.status_code == 400
    r = client.get("/touch/api/song_notes", query_string={"song": "nope.mid"})
    assert r.status_code == 404 and r.get_json()["error"] == "not_found"


def _bar_midi(path, tempo_change_tick=3840, pickup=False):
    """One track: 4/4 at 120 bpm (bar = 2 s), tempo halves at tick 3840 (bar = 4 s)."""
    tr = mido.MidiTrack()
    if pickup:
        tr.append(mido.MetaMessage("time_signature", numerator=1, denominator=4, time=0))
    else:
        tr.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    tr.append(mido.MetaMessage("set_tempo", tempo=500000, time=0))
    tick = 0
    for k in range(16):  # 16 quarter notes = 4 bars (plus a pickup beat when pickup)
        if pickup and k == 1:
            tr.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
        if tick == tempo_change_tick:
            tr.append(mido.MetaMessage("set_tempo", tempo=1000000, time=0))
        tr.append(mido.Message("note_on", note=60, velocity=64, time=0))
        tr.append(mido.Message("note_off", note=60, velocity=0, time=480))
        tick += 480
    mid = mido.MidiFile(ticks_per_beat=480)
    mid.tracks.append(tr)
    mid.save(path)


def test_bars_follow_tempo_changes(tmp_path):
    p = str(tmp_path / "bars.mid")
    _bar_midi(p)
    res = extract_notes(p)
    assert res["bars"] == pytest.approx([0.0, 2.0, 4.0, 8.0])
    # Same time base as the notes: the note on the third bar line starts there.
    assert [n["t"] for n in res["notes"]][8] == pytest.approx(4.0)
    assert [n["t"] for n in res["notes"]][12] == pytest.approx(8.0)


def test_bars_pickup_is_its_own_measure(tmp_path):
    p = str(tmp_path / "pickup.mid")
    _bar_midi(p, tempo_change_tick=-1, pickup=True)  # 1/4 pickup, then 4/4; no tempo change
    assert extract_notes(p)["bars"] == pytest.approx([0.0, 0.5, 2.5, 4.5, 6.5])


def test_bars_default_four_four(tmp_path):
    p = str(tmp_path / "plain.mid")
    _make_midi(p, 1)  # no time signature, 120 bpm default; last event at 1 beat
    assert extract_notes(p)["bars"] == pytest.approx([0.0])


def test_bars_fur_elise():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "Songs", "Ludwig van Beethoven - Fur Elise.mid")
    if not os.path.exists(path):
        pytest.skip("Für Elise no disponible")
    res = extract_notes(path)
    bars = res["bars"]
    assert len(bars) > 10
    assert bars == sorted(bars) and bars[0] == 0
    # 1/8 pickup (Mi Re#), then 3/8 measures: the third note (Mi) is the first downbeat,
    # in the notes' own time base (which skips meta-message delta times, like the engine).
    assert bars[1] == pytest.approx(res["notes"][2]["t"], abs=1e-3)
    assert bars[2] - bars[1] == pytest.approx(3 * 0.4166665, abs=0.02)


def test_song_notes_rejects_symlink_escape(tmp_path):
    """A .mid symlink inside the songs dir that points outside it is refused."""
    from webinterface import webinterface
    client, _ = make_client(str(tmp_path))
    songs = tmp_path / "linked"
    songs.mkdir()
    outside = tmp_path / "outside.mid"
    shutil.copy(SONGS[0], outside)
    os.symlink(outside, songs / "escape.mid")
    webinterface.config["PLV_SONGS_DIR"] = str(songs)
    try:
        r = client.get("/touch/api/song_notes", query_string={"song": "escape.mid"})
        assert r.status_code == 400 and r.get_json()["error"] == "invalid_song"
    finally:
        webinterface.config.pop("PLV_SONGS_DIR", None)
