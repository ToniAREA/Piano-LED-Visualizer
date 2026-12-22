"""The songs sound on the piano about as loud as somebody practising (lib/song_volume.py)."""
import mido
import pytest

from lib import song_volume as sv
from test_song_position import _start, _until, engine  # noqa: F401  (fixture)


def _on(velocity):
    return mido.Message("note_on", note=60, velocity=velocity)


def test_every_song_comes_to_the_same_volume():
    for typical in (33, 80, 127):
        level = sv.level_of([_on(typical)] * 3 + [_on(0)])
        assert sv.at_volume(_on(typical), level, 40).velocity == 51


def test_soft_and_loud_parts_are_kept():
    soft, usual, loud = (sv.at_volume(_on(v), 90, 40).velocity for v in (50, 90, 120))
    assert soft < usual < loud
    assert sv.at_volume(_on(1), 90, 10).velocity == sv.SOFTEST and sv.at_volume(_on(127), 64, 100).velocity == 127


def test_other_messages():
    off, pedal = mido.Message("note_off", note=60), mido.Message("control_change", control=64, value=127)
    assert sv.at_volume(off, 90, 40) is off and sv.at_volume(pedal, 90, 40) is pedal and sv.at_volume(_on(0), 90, 40).velocity == 0
    assert sv.at_volume(mido.Message("control_change", control=7, value=127), 90, 40) is None


@pytest.mark.parametrize("value, result", [(None, 40), ("x", 40), ("0", 40), ("70", 70), (44, 40), (500, 100)])
def test_valid(value, result):
    assert sv.valid(value) == result


def test_the_volume_changes_while_a_song_plays(engine):  # noqa: F811
    e = engine
    before = [m.velocity for m in e.le.song_tracks if m.type == "note_on"]
    _start(e)
    assert {m.velocity for _, m in e.sent if m.type == "note_on"} == {51}
    res = e.client.post("/touch/api/practice/volume", json={"volume": 80})
    assert res.get_json()["volume"] == 80
    _until(lambda: e.sent[-1][1].type == "note_on" and e.sent[-1][1].velocity == 102)
    assert [m.velocity for m in e.le.song_tracks if m.type == "note_on"] == before   # the lights use these
    assert e.client.get("/touch/api/practice/state").get_json()["volume"] == 80
    for bad in (0, 101, "50", True, None):
        assert e.client.post("/touch/api/practice/volume", json={"volume": bad}).status_code == 400
