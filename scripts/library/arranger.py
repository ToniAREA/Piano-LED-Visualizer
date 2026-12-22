"""Small arranger: a melody plus chord symbols -> right and left hand note lists.

The melody uses the bar-checked notation of ``scripts/course/lessons.py``. Chords are written
one bar at a time (``"C | F G7 | -"``): the chords of a bar share it equally and ``-`` is silence.
"""
import re

from scripts.course.lessons import parse

_CHORD = re.compile(r"^([A-G])([#b]?)(m7|m|7|)$")
_STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_SHAPE = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 10), "m7": (0, 3, 10)}
STYLES = ("bass", "block", "waltz", "march", "arp")


def _place(pitch_class, low):
    """Lowest pitch >= low with that pitch class."""
    return low + (pitch_class - low) % 12


def _chord(name, transpose):
    match = _CHORD.match(name)
    if not match:
        raise ValueError(f"bad chord {name!r}")
    letter, accidental, kind = match.groups()
    root = _STEP[letter] + {"": 0, "#": 1, "b": -1}[accidental] + transpose
    return [(root + step) % 12 for step in _SHAPE[kind]]


def melody(text, meter, transpose=0):
    return [(None if p is None else tuple(n + transpose for n in p) if isinstance(p, tuple)
             else p + transpose, beats) for p, beats in parse(text, meter)]


def _spans(part):
    now = 0.0
    for pitch, beats in part:
        yield now, now + beats, pitch
        now += beats


def accompany(chords, right, meter, style, transpose=0):
    """Left hand for ``right`` (a parsed melody) in one of STYLES."""
    if style not in STYLES:
        raise ValueError(f"unknown style {style!r}")
    per_bar = meter[0] * 4 / meter[1]
    bars = [bar.split() for bar in chords.split("|")]
    total = sum(beats for _, beats in right)
    if abs(len(bars) * per_bar - total) > 1e-9:
        raise ValueError(f"{len(bars)} chord bars for {total / per_bar} bars of melody")
    sounding = [(a, b, min(p) if isinstance(p, tuple) else p)
                for a, b, p in _spans(right) if p is not None]
    left = []
    now = 0.0

    def add(pitches, beats):
        nonlocal now
        # The hands must not share keys: drop what reaches the melody.
        top = min([p for a, b, p in sounding if a < now + beats - 1e-9 and b > now + 1e-9],
                  default=128)
        first = pitches[0]
        while first >= top:
            first -= 12
        keep = sorted({first} | {p for p in pitches[1:] if p < top})
        left.append((tuple(keep) if len(keep) > 1 else keep[0], beats))
        now += beats

    for bar in bars:
        length = per_bar / len(bar)
        for name in bar:
            if name == "-":
                left.append((None, length))
                now += length
                continue
            classes = _chord(name, transpose)
            root = _place(classes[0], 41)
            close = [_place(c, 48) for c in classes]
            upper = sorted(p for p in (_place(c, 50) for c in classes[1:]) if p > root)
            if style == "bass":
                add([root], length)
            elif style == "block":
                add(sorted(close), length)
            elif style == "waltz" and length == 3:
                add([root], 1)
                add(upper, 1)
                add(upper, 1)
            elif style == "march" and length % 1 == 0 and length >= 2:
                for beat in range(int(length)):
                    add(upper if beat % 2 else [root], 1)
            elif style == "arp" and length % 0.5 == 0:
                fifth = _place(classes[2], root)
                third = _place(classes[1], fifth)
                shape = (root, fifth, third, fifth)
                if per_bar == 3:
                    shape = (root, fifth, third, _place(classes[0], third), third, fifth)
                for step in range(int(length / 0.5)):
                    add([shape[step % len(shape)]], 0.5)
            else:
                add(sorted(close), length)
    return left
