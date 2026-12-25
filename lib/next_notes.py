"""The help «Notas siguientes» on the LED strip: the notes that come after the current ones fade
in, in the colour of their hand but much dimmer, and wait there until it is their turn.

LearnMIDI's thread owns it: it says which LEDs it lights and calls step() while it waits."""
import time

import mido

from lib.functions import get_note_position
from lib.rpi_drivers import Color

LEVEL = 0.2      # of the light of the current notes
FADE = 0.7       # seconds to appear


def next_group(tracks, cut, end, hands, skip=()):
    """The notes that start together first from cut on: [(note, channel)]. hands: 0 both, else a channel."""
    group, found = [], False
    for msg in tracks[cut:end]:
        if found and msg.time > 0:
            break
        if msg.is_meta or msg.type != "note_on" or msg.velocity == 0 or msg.channel not in (1, 2) \
                or (hands and msg.channel != hands):
            continue
        found = True
        if msg.note not in skip:
            group.append((msg.note, msg.channel))
    return group


class NextNotes:
    def __init__(self, learning):
        self.learning = learning
        self.reset()

    def reset(self):
        """The strip was wiped and the music starts at another place."""
        self.place = None       # (cut, end) to look from; None: nothing to show
        self.lit = set()        # LEDs of the current notes
        self.wrong = set()      # LEDs in red
        self.soon = {}          # LED -> [colour, since, what it shows now]
        self._for = None

    def current(self, led, on):
        """The engine lit or turned off the LED of a current note."""
        (self.lit.add if on else self.lit.discard)(led)
        self.soon.pop(led, None)

    def mistake(self, led, on):
        (self.wrong.add if on else self.wrong.discard)(led)
        if led in self.soon:
            self.soon[led][2] = None

    def wiped(self):
        """The notes were played and the strip is dark: only what comes next goes on."""
        self.lit.clear()
        self.wrong.clear()
        for item in self.soon.values():
            item[2] = None

    def _look(self):
        le = self.learning
        key = (self.place, le.hands, le.show_future_notes, le.hand_colorR, le.hand_colorL, frozenset(self.lit))
        if key == self._for:
            return False
        self._for = key
        found = {}
        if self.place is not None and le.show_future_notes == 1:
            for note, channel in next_group(le.song_tracks, *self.place, le.hands):
                led = get_note_position(note, le.ledstrip, le.ledsettings)
                color = le.hand_colorList[le.hand_colorR if channel == 1 else le.hand_colorL]
                if led not in self.lit and any(color):
                    found[led] = color
        gone = [led for led in self.soon if led not in found]
        for led in gone:
            del self.soon[led]
            if led not in self.lit and led not in self.wrong:
                le.ledstrip.strip.setPixelColor(led, Color(0, 0, 0))
        for led, color in found.items():
            if led not in self.soon or self.soon[led][0] != color:
                self.soon[led] = [color, time.monotonic(), None]
        return bool(gone)

    def step(self):
        """Draw what changed since the last call."""
        strip, changed = self.learning.ledstrip.strip, self._look()
        gamma = getattr(self.learning.ledstrip, "led_gamma", 1) or 1
        for led, item in self.soon.items():
            if led in self.wrong:
                continue
            part = min(1.0, (time.monotonic() - item[1]) / FADE)
            level = (LEVEL * part) ** (1 / gamma)          # the strip's gamma would hide a dim light
            shown = tuple(int(c * level) for c in item[0])
            if shown != item[2]:
                item[2], changed = shown, True
                strip.setPixelColor(led, Color(*shown))
        if changed:
            strip.show()
