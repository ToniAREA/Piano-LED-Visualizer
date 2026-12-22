"""Listening to a song from the list (lib/song_preview.py)."""
import time
import types

import mido
import pytest

from lib import song_preview
from touch_harness import make_client


@pytest.fixture
def env(tmp_path):
    from webinterface import webinterface
    songs = tmp_path / "Songs"
    songs.mkdir()
    mid = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.Message("control_change", control=64, value=127, time=0))
    for k in range(40):                                # after 4 s of silence, a note every 0.1 s
        track.append(mido.Message("note_on", note=40 + k, velocity=100, time=3840 if k == 0 else 0))
        track.append(mido.Message("note_off", note=40 + k, time=96))
    for name in ("a.mid", "b.mid"):
        mid.save(songs / name)
    (songs / "bad.mid").write_bytes(b"nothing")
    webinterface.config["PLV_SONGS_DIR"] = str(songs)
    client, state = make_client(str(tmp_path))
    sent = []
    before = getattr(state, "midiports", None)
    state.midiports = types.SimpleNamespace(playport=types.SimpleNamespace(send=sent.append))
    state.learning.song_volume = 40
    yield types.SimpleNamespace(state=state, sent=sent, post=lambda song: client.post("/touch/api/preview", json={"song": song}),
                                playing=lambda: client.get("/touch/api/practice/state").get_json()["preview"])
    song_preview.stop()
    state.midiports = before
    webinterface.config.pop("PLV_SONGS_DIR", None)


def _until(ok):
    end = time.monotonic() + 3
    while not ok():
        assert time.monotonic() < end, "timeout"
        time.sleep(0.01)


def _notes(sent, kind):
    return [m.note for m in sent if m.type == kind]


def test_plays_at_once_and_stops_clean(env):
    res = env.post("a.mid")
    assert res.status_code == 200 and res.get_json()["seconds"] == pytest.approx(4, abs=0.1)
    _until(lambda: len(_notes(env.sent, "note_on")) >= 3)          # without the silence at the start
    assert env.playing() == "a.mid"
    assert {m.velocity for m in env.sent if m.type == "note_on"} == {51}
    assert env.post(None).status_code == 200 and env.playing() is None
    count = len(env.sent)
    assert set(_notes(env.sent, "note_on")) == set(_notes(env.sent, "note_off"))
    assert env.sent[-1].type == "control_change" and env.sent[-1].value == 0
    time.sleep(0.25)
    assert len(env.sent) == count


def test_another_song_replaces_it_and_practising_ends_it(env):
    env.post("a.mid")
    env.post("b.mid")
    assert env.playing() == "b.mid"
    env.state.learning.is_started_midi = True
    _until(lambda: env.playing() is None)
    assert env.post("a.mid").get_json()["error"] == "busy"


def test_what_cannot_be_played(env):
    for song in ("../x.mid", "none.mid", "bad.mid", 3):
        assert env.post(song).get_json()["error"] == "invalid_song"
    env.state.midiports.playport = None
    assert env.post("a.mid").get_json()["error"] == "no_piano"
