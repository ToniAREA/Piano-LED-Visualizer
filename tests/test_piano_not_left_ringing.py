"""What the practice engine sends to the piano never stays on: no held note, no pedal left down,
and nothing on the channel of the piano's own keys."""
import time

import mido

from test_song_position import _start, _until, engine  # noqa: F401 (fixture)

KEYS = 0                       # the channel the piano's keys play on


def _left_on(sent):
    notes, pedals = set(), set()
    for _, m in sent:
        if m.type == "control_change" and m.control == 64:
            (pedals.add if m.value else pedals.discard)(m.channel)
        elif m.type == "note_on" and m.velocity:
            notes.add((m.channel, m.note))
        elif m.type in ("note_on", "note_off"):
            notes.discard((m.channel, m.note))
    return notes, pedals


def _load(le, messages):
    le.song_tracks = [mido.MetaMessage("set_tempo", tempo=500000, time=0)] + messages
    le.notes_time = [0.0] * len(messages)


def test_pedal_and_sound_of_a_song_never_reach_the_keys(engine):
    head = [mido.Message("program_change", channel=KEYS, program=1),
            mido.Message("control_change", channel=KEYS, control=91, value=127),
            mido.Message("control_change", channel=KEYS, control=64, value=127)]
    _load(engine.le, head + engine.le.song_tracks[1:])
    _start(engine)
    engine.le.is_started_midi = False            # stopped half way, with the pedal down
    engine.le.t.join(3)
    assert not [m for _, m in engine.sent if m.channel == KEYS]
    assert {m.type for _, m in engine.sent} == {"note_on", "note_off", "control_change"}
    assert [m for _, m in engine.sent if m.type == "control_change" and m.value == 127]
    assert _left_on(engine.sent) == (set(), set())


def _accompanied():
    """The right hand is the player's; the left holds 48, releases it and strikes it again."""
    M = mido.Message
    return [M("note_on", channel=2, note=48, velocity=80, time=0),
            M("note_on", channel=1, note=60, velocity=80, time=96),
            M("note_off", channel=2, note=48, velocity=0, time=0),
            M("note_on", channel=2, note=50, velocity=80, time=0),
            M("note_off", channel=1, note=60, velocity=0, time=960),
            M("note_on", channel=1, note=62, velocity=80, time=0),
            M("note_off", channel=1, note=62, velocity=0, time=960)]


def test_wrong_key_does_not_leave_the_accompaniment_ringing(engine):
    le = engine.le
    le.practice, le.hands = 0, 1
    _load(le, _accompanied())
    import threading
    le.t = threading.Thread(target=le.learn_midi, daemon=True)
    le.t.start()
    _until(lambda: len(le.pending_software_notes) == 2)
    assert _left_on(engine.sent)[0] == {(2, 48)}
    le.midiports.midi_queue.append((mido.Message("note_on", note=61, velocity=70), time.time(), "piano"))
    _until(lambda: not le.pending_software_notes)
    _until(lambda: _left_on(engine.sent)[0] == set(), 1)
    assert engine.on() == [48]                   # the new note was dropped, as before
