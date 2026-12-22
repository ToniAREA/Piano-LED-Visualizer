"""Moving through a song and marking a section while the engine plays it."""
import threading
import time
import types
from collections import deque

import mido
import pytest

from lib import song_position as sp
from touch_harness import make_client


def _song(notes=20, step=0.1):
    """One note every `step` seconds (right hand), each as long as the step, after a tempo message."""
    ticks = int(step * 960)  # 480 ticks a beat at 120 bpm
    tracks, times = [mido.MetaMessage("set_tempo", tempo=500000, time=0)], []
    for k in range(notes):
        for kind, wait in (("note_on", 0), ("note_off", ticks)):
            tracks.append(mido.Message(kind, channel=1, note=40 + k, velocity=80 if wait == 0 else 0, time=wait))
            times.append(k * step + (step if wait else 0))
    return tracks, times


@pytest.fixture
def engine(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    from lib import learnmidi
    monkeypatch.setattr(learnmidi, "fastColorWipe", lambda *a, **k: None)
    monkeypatch.setattr(learnmidi, "get_note_position", lambda *a, **k: 0)
    client, state = make_client(str(tmp_path))
    sent = []
    settings = types.SimpleNamespace(
        get_setting_value=lambda name: "[[0,255,0],[0,0,255]]" if name == "hand_colorList" else
        {"end_point": "100", "set_tempo": "100", "practice": "2"}.get(name, "0"),
        change_setting_value=lambda *a: None)
    strip = types.SimpleNamespace(setPixelColor=lambda *a: None, show=lambda: None)
    ports = types.SimpleNamespace(midi_queue=deque(), midifile_queue=deque(), last_activity=0,
                                  playport=types.SimpleNamespace(send=lambda m: sent.append((time.monotonic(), m))))
    le = learnmidi.LearnMIDI(settings, None, ports, types.SimpleNamespace(strip=strip))
    le.song_tracks, le.notes_time = _song()
    le.loading, le.current_song_name = 4, "a.mid"
    state.learning = le
    yield types.SimpleNamespace(le=le, client=client, sent=sent, state=state,
                                on=lambda: [m.note for _, m in sent if m.type == "note_on"])
    le.is_started_midi = False
    if le.t and le.t.is_alive():
        le.t.join(3)


def _start(e):
    e.le.t = threading.Thread(target=e.le.learn_midi, daemon=True)
    e.le.t.start()
    _until(lambda: len(e.on()) >= 3)


def _until(ok, seconds=5):
    end = time.monotonic() + seconds
    while not ok():
        assert time.monotonic() < end, "timeout"
        time.sleep(0.005)


def _post(e, name, **body):
    res = e.client.post("/touch/api/practice/" + name, json=body)
    return res.status_code, res.get_json()


def test_cuts_and_percentages():
    tracks, times = _song(4)
    assert sp.cut_of(tracks, 0) == 1 and sp.cut_of(tracks, 99) == len(tracks)
    cut, wait = sp.seek_place(tracks, times, 0.15)
    assert tracks[cut].type == "note_off" and wait == pytest.approx(0.05)
    assert sp.start_cut(tracks, times, 0) == 0                          # the whole song
    assert tracks[sp.start_cut(tracks, times, 0.25)].note in (41, 42)   # with the note at 0.2
    assert sp.end_cut(tracks, times, 9) == len(tracks)
    for cut in range(len(tracks) + 1):
        assert int(sp.percent_of(tracks, cut) * len(tracks) / 100) == cut


def test_hold_and_move(engine):
    e = engine
    _start(e)
    code, body = _post(e, "seek", hold=True)
    assert code == 200
    _until(lambda: e.le.seek_done == body["seek"])
    held = len(e.on())
    ons = {m.note for _, m in e.sent if m.type == "note_on"}
    offs = {m.note for _, m in e.sent if m.type == "note_off"}
    assert ons == offs                                                   # nothing left sounding
    time.sleep(0.3)
    assert len(e.on()) == held
    code, body = _post(e, "seek", pos=1.5)
    _until(lambda: len(e.on()) > held + 1)
    assert e.on()[held:held + 2] == [55, 56]                             # at once, without the 1 s count-in
    state = e.client.get("/touch/api/practice/state").get_json()
    assert state["seek_done"] == body["seek"] and state["idx"] >= state["from_idx"] >= 29


def test_move_back_while_waiting_for_the_player(engine):
    e = engine
    e.le.practice = 0
    e.le.t = threading.Thread(target=e.le.learn_midi, daemon=True)
    e.le.t.start()
    _until(lambda: (e.le.play_idx or 0) >= 2)
    _, body = _post(e, "seek", pos=1.0)
    _until(lambda: e.le.seek_done == body["seek"] and e.le.play_idx > e.le.from_idx)
    assert e.le.is_started_midi and 19 <= e.le.from_idx <= 20


def test_flags_loop_without_stopping(engine):
    e = engine
    _start(e)
    code, body = _post(e, "section", mark="start", pos=0.2)
    assert code == 200 and body["end_point"] == 100
    before = len(e.on())
    code, body = _post(e, "section", mark="end", pos=0.6)
    assert body["loop"] is True
    e.le.seek(sp.cut_of(e.le.song_tracks, body["start_idx"]))
    before = len(e.on())
    _until(lambda: len(e.on()) >= before + 9, 8)
    first = e.on()[before:]
    assert first.count(42) >= 2 and max(first[2:]) <= 47                 # round and round
    code, body = _post(e, "section", mark="clear")
    assert (body["start_point"], body["end_point"], body["loop"]) == (0, 100, False)


def test_flag_on_the_wrong_side_removes_the_other(engine):
    e = engine
    _start(e)
    _post(e, "section", mark="start", pos=1.0)
    _, body = _post(e, "section", mark="end", pos=0.5)
    assert body["start_point"] == 0 and body["end_point"] < 40
    _, body = _post(e, "section", mark="start", pos=1.5)
    assert body["end_point"] == 100 and body["start_point"] > 70


def test_errors(engine):
    e = engine
    assert _post(e, "seek", pos=1)[1]["error"] == "not_playing"
    assert _post(e, "section", mark="clear")[1]["error"] == "not_playing"
    for body in ({}, {"pos": "x"}, {"pos": True}, {"hold": 1}):
        assert _post(e, "seek", **body)[0] == 400
    assert _post(e, "section", mark="end")[0] == 400
