"""«Notas siguientes» on the LED strip while practising (lib/next_notes.py)."""
import time

import mido
import pytest

from lib import next_notes as nn
from test_song_position import _until, engine  # noqa: F401  (fixture)

GREEN, BLUE = (0, 255, 0), (0, 0, 255)


def _msg(kind, note, wait=0, channel=1):
    return mido.Message(kind, channel=channel, note=note, velocity=80 if kind == "note_on" else 0, time=wait)


def _song():
    """Note 40; then 50 (right) with 60 (left); then 50 again; 100 ms each."""
    tracks = [mido.MetaMessage("set_tempo", tempo=500000, time=0)]
    for group in ([(40, 1)], [(50, 1), (60, 2)], [(50, 1)]):
        tracks += [_msg("note_on", n, 0, c) for n, c in group]
        tracks += [_msg("note_off", n, 96 if k == 0 else 0, c) for k, (n, c) in enumerate(group)]
    times, now = [], 0.0
    for msg in tracks[1:]:
        now += msg.time / 960
        times.append(now)
    return tracks, times


@pytest.fixture
def strip(engine, monkeypatch):  # noqa: F811
    from lib import learnmidi
    le, leds, shown = engine.le, {}, []

    def paint(led, color):
        leds[led] = (color >> 16 & 255, color >> 8 & 255, color & 255)

    monkeypatch.setattr(learnmidi, "fastColorWipe", lambda s, update, x: leds.clear())
    monkeypatch.setattr(learnmidi, "get_note_position", lambda note, *a: note)
    monkeypatch.setattr(nn, "get_note_position", lambda note, *a: note)
    monkeypatch.setattr(nn, "FADE", 0.1)
    le.ledstrip.strip.setPixelColor = paint
    le.ledstrip.strip.show = lambda: shown.append({k: v for k, v in leds.items() if any(v)})
    le.song_tracks, le.notes_time = _song()
    le.hand_colorL, le.show_future_notes, le.practice = 1, 1, 0
    engine.shown = shown
    engine.lit = lambda: {k: v for k, v in leds.items() if any(v)}
    return engine


def _play(e):
    import threading
    e.le.t = threading.Thread(target=e.le.learn_midi, daemon=True)
    e.le.t.start()


def _dim(color):
    return tuple(int(c * nn.LEVEL) for c in color)


def _press(e, *notes):
    for note in notes:
        e.le.midiports.midi_queue.append((mido.Message("note_on", note=note, velocity=70), time.time(), "piano"))


def test_the_next_notes_fade_in_dimmer_in_the_colour_of_their_hand(strip):
    _play(strip)
    _until(lambda: strip.lit() == {40: GREEN, 50: _dim(GREEN), 60: _dim(BLUE)})
    greens = [f[50][1] for f in strip.shown if 50 in f]
    assert greens == sorted(greens) and len(set(greens)) >= 3             # little by little
    _press(strip, 40)
    _until(lambda: strip.lit() == {50: GREEN, 60: BLUE})                  # their turn (50 comes again: it is lit)
    after = strip.shown[[40 in f for f in strip.shown].index(True):]
    gone = next(k for k, f in enumerate(after) if 40 not in f)
    assert all(50 in f and 60 in f for f in after[gone:])                 # without a blink between
    _press(strip, 50, 60)
    _until(lambda: strip.lit() == {50: GREEN})


def test_turned_off_while_it_waits_and_on_again(strip):
    _play(strip)
    _until(lambda: 50 in strip.lit())
    strip.le.show_future_notes = 0
    _until(lambda: strip.lit() == {40: GREEN})
    strip.le.show_future_notes = 1
    _until(lambda: strip.lit().get(50) == _dim(GREEN))


def test_only_the_hand_that_practises(strip):
    strip.le.hands = 1
    _play(strip)
    _until(lambda: strip.lit() == {40: GREEN, 50: _dim(GREEN)})


def test_a_mistake_on_a_coming_note_is_red_until_released(strip):
    strip.le.show_wrong_notes = 1
    _play(strip)
    _until(lambda: strip.lit().get(50) == _dim(GREEN))
    _press(strip, 50)
    _until(lambda: strip.lit().get(50) == (255, 0, 0))
    time.sleep(0.05)
    assert strip.lit()[50] == (255, 0, 0)
    strip.le.midiports.midi_queue.append((mido.Message("note_off", note=50), time.time(), "piano"))
    _until(lambda: strip.lit().get(50) == _dim(GREEN))


def test_also_when_the_song_does_not_wait(strip):
    strip.le.practice = 2
    _play(strip)
    _until(lambda: any(f.get(40) == GREEN and 0 < f.get(50, (0, 0, 0))[1] <= _dim(GREEN)[1] for f in strip.shown))
    _until(lambda: not strip.le.is_started_midi or not strip.le.t.is_alive() or len(strip.on()) >= 4)


def test_it_does_not_look_past_the_section():
    tracks, _ = _song()
    assert nn.next_group(tracks, 2, len(tracks), 0) == [(50, 1), (60, 2)]
    assert nn.next_group(tracks, 2, 3, 0) == []
