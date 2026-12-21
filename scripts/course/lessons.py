"""The 24 lessons of the beginner course, in 6 blocks of 4 (spec §4b «Curso de piano»).

Each hand is written bar by bar in a small text notation and parsed into
``[(pitch, beats), ...]``: ``C4:2`` is a half note on middle C, ``F#4:1`` a quarter,
``Bb3:0.5`` an eighth, ``R:4`` a whole-bar rest and ``C3+E3+G3:4`` a chord (a tuple of
pitches). ``|`` separates bars and every bar must fill the time signature, so a typo
fails at import time instead of shifting the rest of the lesson.

Grading for two absolute beginners (a parent and a 9-year-old):
- Lessons 1-2 use only whole and half notes; quarters arrive in lesson 7, eighths in
  block 4 (lesson 16).
- The left hand starts alone, answered by the right (lesson 3), then the hands alternate
  (5) before playing together in long notes (6).
- Every exercise, and so every lesson, ends on the tonic.
- Block 6 uses public-domain melodies only (traditional / classical).
"""
import re

_NOTE = re.compile(r"^([A-G])([#b]?)(-?\d)$")
_STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def _pitch(name):
    match = _NOTE.match(name)
    if not match:
        raise ValueError(f"bad note {name!r}")
    letter, accidental, octave = match.groups()
    return 12 * (int(octave) + 1) + _STEP[letter] + {"": 0, "#": 1, "b": -1}[accidental]


def parse(text, meter=(4, 4)):
    """Bar-checked notation -> [(pitch | (pitch, ...) | None, beats), ...]."""
    per_bar = meter[0] * 4 / meter[1]
    events = []
    for number, bar in enumerate(text.split("|"), start=1):
        filled = 0.0
        for token in bar.split():
            name, _, beats = token.partition(":")
            beats = float(beats)
            if name == "R":
                pitch = None
            elif "+" in name:
                pitch = tuple(_pitch(n) for n in name.split("+"))
            else:
                pitch = _pitch(name)
            events.append((pitch, beats))
            filled += beats
        if abs(filled - per_bar) > 1e-9:
            raise ValueError(f"bar {number} has {filled} beats, expected {per_bar}: {bar!r}")
    return events


def _rest(bars, meter=(4, 4)):
    return " | ".join([f"R:{meter[0]}"] * bars)


def _lesson(n, title, level, hands, tempo, key, right, left="", meter=(4, 4)):
    return {
        "n": n, "block": (n - 1) // 4 + 1, "title": title, "level": level, "hands": hands,
        "tempo": tempo, "meter": meter, "key": key,
        "right": parse(right, meter), "left": parse(left, meter) if left else [],
    }


# Chords for the left hand (all within C3-G4).
I_C, IV_C, V_C = "C3+E3+G3", "C3+F3+A3", "D3+G3+B3"
I_G, IV_G, V_G = "G3+B3+D4", "G3+C4+E4", "F#3+A3+D4"
I_F, IV_F, V_F = "F3+A3+C4", "F3+Bb3+D4", "E3+G3+C4"


LESSONS = [
    # ── Bloque 1 · Posición de Do ─────────────────────────────────────────────
    # 1. Right hand thumb, index, middle: C D E, whole notes then half notes.
    _lesson(1, "Do, Re, Mi", 1, 1, 60, "C",
            "C4:4 | D4:4 | E4:4 | R:4 | E4:4 | D4:4 | C4:4 | R:4 |"
            "C4:2 D4:2 | E4:2 R:2 | E4:2 D4:2 | C4:2 R:2 |"
            "C4:2 D4:2 | E4:2 D4:2 | E4:2 D4:2 | C4:4"),
    # 2. All five fingers C-G, step by step, half notes.
    _lesson(2, "Cinco dedos", 1, 1, 64, "C",
            "C4:2 D4:2 | E4:2 F4:2 | G4:4 | R:4 | G4:2 F4:2 | E4:2 D4:2 | C4:4 | R:4 |"
            "C4:2 D4:2 | E4:4 | D4:2 E4:2 | F4:4 | E4:2 F4:2 | G4:4 |"
            "F4:2 E4:2 | D4:4 | E4:2 D4:2 | C4:4"),
    # 3. The left hand plays a short phrase in C3-G3 and the right hand echoes it.
    _lesson(3, "La mano izquierda", 1, 2, 64, "C",
            f"{_rest(2)} | C4:2 D4:2 | E4:4 |"
            f"{_rest(2)} | E4:2 F4:2 | G4:4 | {_rest(2)} | G4:2 F4:2 | E4:4 |"
            f"{_rest(2)} | E4:2 D4:2 | C4:4 | {_rest(3)}",
            f"C3:2 D3:2 | E3:4 | {_rest(2)} |"
            f"E3:2 F3:2 | G3:4 | {_rest(2)} | G3:2 F3:2 | E3:4 | {_rest(2)} |"
            f"E3:2 D3:2 | C3:4 | {_rest(2)} | C3:2 D3:2 | E3:2 D3:2 | C3:4"),
    # 4. Skips C-E-G, then a first 5-note melody.
    _lesson(4, "Saltos y primera melodía", 1, 1, 66, "C",
            "C4:2 E4:2 | G4:4 | G4:2 E4:2 | C4:4 |"
            "C4:2 E4:2 | D4:2 F4:2 | E4:2 G4:2 | C4:4 |"
            "C4:2 E4:2 | G4:2 E4:2 | F4:2 D4:2 | E4:4 |"
            "G4:2 F4:2 | E4:2 D4:2 | E4:2 D4:2 | C4:4"),

    # ── Bloque 2 · Las dos manos ──────────────────────────────────────────────
    # 5. Question (right) and answer (left), one bar each: never together yet.
    _lesson(5, "Pregunta y respuesta", 1, 2, 66, "C",
            "C4:2 D4:2 | R:4 | E4:2 F4:2 | R:4 | G4:2 F4:2 | R:4 | E4:2 D4:2 | R:4 |"
            "C4:2 E4:2 | R:4 | D4:2 F4:2 | R:4 | E4:2 F4:2 | R:4 | D4:2 C4:2 | R:4",
            "R:4 | E3:2 D3:2 | R:4 | G3:4 | R:4 | E3:2 F3:2 | R:4 | C3:4 |"
            "R:4 | G3:2 E3:2 | R:4 | G3:4 | R:4 | G3:2 F3:2 | R:4 | C3:4"),
    # 6. Both hands together, same note names an octave apart, long notes.
    _lesson(6, "Las dos a la vez", 1, 2, 60, "C",
            "C4:4 | D4:4 | E4:4 | R:4 | E4:4 | D4:4 | C4:4 | R:4 |"
            "C4:4 | D4:4 | E4:4 | F4:4 | G4:4 | F4:2 E4:2 | D4:4 | C4:4",
            "C3:4 | D3:4 | E3:4 | R:4 | E3:4 | D3:4 | C3:4 | R:4 |"
            "C3:4 | D3:4 | E3:4 | F3:4 | G3:4 | F3:2 E3:2 | D3:4 | C3:4"),
    # 7. First quarter notes in the right hand over a held left-hand note.
    _lesson(7, "Melodía y nota larga", 1, 2, 66, "C",
            "C4:1 D4:1 E4:2 | E4:1 F4:1 G4:2 | G4:1 F4:1 E4:1 D4:1 | C4:4 |"
            "E4:1 E4:1 D4:1 D4:1 | C4:1 D4:1 E4:2 | F4:1 E4:1 D4:1 E4:1 | D4:4 |"
            "C4:1 D4:1 E4:2 | E4:1 F4:1 G4:2 | G4:1 F4:1 E4:1 D4:1 | C4:4 |"
            "E4:2 D4:2 | E4:1 F4:1 G4:2 | F4:1 E4:1 D4:2 | C4:4",
            "C3:4 | C3:4 | G3:4 | C3:4 | C3:4 | C3:4 | G3:4 | G3:4 |"
            "C3:4 | C3:4 | G3:4 | C3:4 | C3:4 | C3:4 | G3:4 | C3:4"),
    # 8. First 3/4: a little waltz, left hand in dotted half notes.
    _lesson(8, "Vals de Do", 1, 2, 66, "C",
            "C4:2 E4:1 | G4:3 | F4:2 E4:1 | D4:3 | D4:2 F4:1 | E4:3 | D4:2 E4:1 | C4:3 |"
            "E4:2 F4:1 | G4:3 | G4:2 F4:1 | E4:3 | F4:2 D4:1 | E4:2 C4:1 | D4:3 | C4:3",
            "C3:3 | C3:3 | C3:3 | G3:3 | G3:3 | C3:3 | G3:3 | C3:3 |"
            "C3:3 | C3:3 | G3:3 | C3:3 | G3:3 | C3:3 | G3:3 | C3:3",
            meter=(3, 4)),

    # ── Bloque 3 · Escalas ────────────────────────────────────────────────────
    # 9. C major scale, right hand, thumb under at F: halves, then quarters.
    _lesson(9, "Escala de Do con la derecha", 2, 1, 72, "C",
            "C4:2 D4:2 | E4:2 F4:2 | G4:2 A4:2 | B4:2 C5:2 |"
            "C5:2 B4:2 | A4:2 G4:2 | F4:2 E4:2 | D4:2 C4:2 |"
            "C4:1 D4:1 E4:1 F4:1 | G4:1 A4:1 B4:1 C5:1 | C5:1 B4:1 A4:1 G4:1 | F4:1 E4:1 D4:1 C4:1 |"
            "C4:1 D4:1 E4:1 F4:1 | G4:1 A4:1 B4:1 C5:1 | C5:1 B4:1 A4:1 G4:1 | F4:1 E4:1 D4:1 C4:1 |"
            "C4:4 |"
            # Mini-song: the scale notes as a tune.
            "E4:1 G4:1 C5:2 | B4:1 A4:1 G4:2 | F4:1 E4:1 D4:1 E4:1 | C4:4"),
    # 10. C major scale, left hand alone (middle finger over at A), then hands together.
    _lesson(10, "Escala de Do con las dos manos", 2, 2, 72, "C",
            f"{_rest(8)} |"
            "C4:2 D4:2 | E4:2 F4:2 | G4:2 A4:2 | B4:2 C5:2 |"
            "C5:2 B4:2 | A4:2 G4:2 | F4:2 E4:2 | D4:2 C4:2 | C4:4 |"
            # Mini-song together: melody over long bass notes.
            "E4:2 G4:2 | A4:1 G4:1 F4:2 | D4:2 E4:1 D4:1 | C4:4",
            "C3:2 D3:2 | E3:2 F3:2 | G3:2 A3:2 | B3:2 C4:2 |"
            "C4:2 B3:2 | A3:2 G3:2 | F3:2 E3:2 | D3:2 C3:2 |"
            "C3:2 D3:2 | E3:2 F3:2 | G3:2 A3:2 | B3:2 C4:2 |"
            "C4:2 B3:2 | A3:2 G3:2 | F3:2 E3:2 | D3:2 C3:2 | C3:4 |"
            "C3:4 | F3:4 | G3:4 | C3:4"),
    # 11. G major (one sharp, F#): right hand, left hand, then together.
    _lesson(11, "Escala de Sol", 2, 2, 72, "G",
            "G4:1 A4:1 B4:1 C5:1 | D5:1 E5:1 F#5:1 G5:1 | G5:1 F#5:1 E5:1 D5:1 | C5:1 B4:1 A4:1 G4:1 |"
            f"{_rest(4)} |"
            "G4:2 A4:2 | B4:2 C5:2 | D5:2 E5:2 | F#5:2 G5:2 |"
            "G5:2 F#5:2 | E5:2 D5:2 | C5:2 B4:2 | A4:2 G4:2 | G4:4 |"
            # Mini-song in G.
            "B4:2 D5:2 | C5:1 B4:1 A4:2 | B4:1 A4:1 G4:1 F#4:1 | G4:4",
            f"{_rest(4)} |"
            "G3:1 A3:1 B3:1 C4:1 | D4:1 E4:1 F#4:1 G4:1 | G4:1 F#4:1 E4:1 D4:1 | C4:1 B3:1 A3:1 G3:1 |"
            "G3:2 A3:2 | B3:2 C4:2 | D4:2 E4:2 | F#4:2 G4:2 |"
            "G4:2 F#4:2 | E4:2 D4:2 | C4:2 B3:2 | A3:2 G3:2 | G3:4 |"
            "G3:4 | C4:4 | D4:4 | G3:4"),
    # 12. A minor: right-hand scale, left-hand five-finger position, a sad little song.
    _lesson(12, "La menor, la escala triste", 2, 2, 72, "Am",
            "A4:1 B4:1 C5:1 D5:1 | E5:1 F5:1 G5:1 A5:1 | A5:1 G5:1 F5:1 E5:1 | D5:1 C5:1 B4:1 A4:1 |"
            f"{_rest(4)} |"
            "A4:2 B4:2 | C5:2 B4:2 | A4:1 B4:1 C5:1 D5:1 | E5:4 |"
            "E5:2 D5:2 | C5:2 B4:2 | B4:1 C5:1 B4:2 | A4:4",
            f"{_rest(4)} |"
            "A3:2 B3:2 | C4:2 D4:2 | E4:2 D4:2 | C4:1 B3:1 A3:2 |"
            "A3:4 | E3:4 | D3:4 | E3:4 | C3:4 | E3:4 | E3:4 | A3:4"),

    # ── Bloque 4 · Acordes ────────────────────────────────────────────────────
    # 13. I, IV and V in C as left-hand block chords, then under a melody.
    _lesson(13, "Acordes de Do", 2, 2, 66, "C",
            f"{_rest(8)} |"
            "E4:2 G4:2 | F4:4 | E4:2 C4:2 | D4:4 | E4:1 F4:1 G4:2 | F4:1 E4:1 F4:2 |"
            "D4:1 E4:1 D4:2 | C4:4",
            f"{I_C}:4 | {IV_C}:4 | {I_C}:4 | {V_C}:4 | {I_C}:2 {IV_C}:2 | {I_C}:2 {V_C}:2 |"
            f"{V_C}:4 | {I_C}:4 |"
            f"{I_C}:4 | {IV_C}:4 | {I_C}:4 | {V_C}:4 | {I_C}:4 | {IV_C}:4 | {V_C}:4 | {I_C}:4"),
    # 14. The same idea in G major.
    _lesson(14, "Acordes de Sol", 2, 2, 66, "G",
            f"{_rest(4)} |"
            "B4:2 D5:2 | C5:4 | B4:1 A4:1 G4:2 | A4:4 | B4:1 C5:1 D5:2 | C5:1 B4:1 C5:2 |"
            "A4:1 B4:1 A4:2 | G4:4 |"
            "B4:2 D5:2 | C5:4 | B4:1 A4:1 G4:2 | A4:4 | B4:1 C5:1 D5:2 | C5:1 B4:1 C5:2 |"
            "A4:1 B4:1 A4:2 | G4:4",
            f"{I_G}:4 | {IV_G}:4 | {V_G}:4 | {I_G}:4 |"
            f"{I_G}:4 | {IV_G}:4 | {I_G}:4 | {V_G}:4 | {I_G}:4 | {IV_G}:4 | {V_G}:4 | {I_G}:4 |"
            f"{I_G}:2 {I_G}:2 | {IV_G}:2 {IV_G}:2 | {I_G}:2 {I_G}:2 | {V_G}:2 {V_G}:2 |"
            f"{I_G}:2 {I_G}:2 | {IV_G}:2 {IV_G}:2 | {V_G}:2 {V_G}:2 | {I_G}:4"),
    # 15. F major: its scale (one flat, Bb), its chords, the same song shape.
    _lesson(15, "Escala y acordes de Fa", 2, 2, 66, "F",
            "F4:1 G4:1 A4:1 Bb4:1 | C5:1 D5:1 E5:1 F5:1 | F5:1 E5:1 D5:1 C5:1 | Bb4:1 A4:1 G4:1 F4:1 |"
            f"{_rest(4)} |"
            "A4:2 C5:2 | Bb4:4 | A4:1 G4:1 F4:2 | G4:4 | A4:1 Bb4:1 C5:2 | Bb4:1 A4:1 Bb4:2 |"
            "G4:1 A4:1 G4:2 | F4:4",
            f"{_rest(4)} |"
            f"{I_F}:4 | {IV_F}:4 | {V_F}:4 | {I_F}:4 |"
            f"{I_F}:4 | {IV_F}:4 | {I_F}:4 | {V_F}:4 | {I_F}:4 | {IV_F}:4 | {V_F}:4 | {I_F}:4"),
    # 16. Broken chords (simple Alberti bass): quarters, then the first eighth notes.
    _lesson(16, "Bajo Alberti", 2, 2, 72, "C",
            f"{_rest(4)} |"
            "E4:2 G4:2 | F4:4 | E4:2 C4:2 | D4:4 | E4:2 F4:2 | A4:2 F4:2 | D4:2 G4:2 | C4:4 |"
            "E4:4 | F4:4 | D4:4 | C4:4",
            "C3:1 G3:1 E3:1 G3:1 | C3:1 A3:1 F3:1 A3:1 | D3:1 B3:1 G3:1 B3:1 | C3:1 G3:1 E3:1 G3:1 |"
            "C3:1 G3:1 E3:1 G3:1 | C3:1 A3:1 F3:1 A3:1 | C3:1 G3:1 E3:1 G3:1 | D3:1 B3:1 G3:1 B3:1 |"
            "C3:1 G3:1 E3:1 G3:1 | C3:1 A3:1 F3:1 A3:1 | D3:1 B3:1 G3:1 B3:1 | C3+E3+G3:4 |"
            "C3:0.5 G3:0.5 E3:0.5 G3:0.5 C3:0.5 G3:0.5 E3:0.5 G3:0.5 |"
            "C3:0.5 A3:0.5 F3:0.5 A3:0.5 C3:0.5 A3:0.5 F3:0.5 A3:0.5 |"
            "D3:0.5 B3:0.5 G3:0.5 B3:0.5 D3:0.5 B3:0.5 G3:0.5 B3:0.5 |"
            "C3:0.5 G3:0.5 E3:0.5 G3:0.5 C3:2"),

    # ── Bloque 5 · Arpegios y agilidad ────────────────────────────────────────
    # 17. One-octave arpeggios: C with each hand, then C, F, G, C together.
    _lesson(17, "Arpegios", 2, 2, 72, "C",
            "C4:1 E4:1 G4:1 C5:1 | C5:1 G4:1 E4:1 C4:1 | C4:1 E4:1 G4:1 C5:1 | C5:1 G4:1 E4:1 C4:1 |"
            f"{_rest(4)} |"
            "C4:1 E4:1 G4:1 C5:1 | C5:1 G4:1 E4:1 C4:1 | F4:1 A4:1 C5:1 F5:1 | F5:1 C5:1 A4:1 F4:1 |"
            "G4:1 B4:1 D5:1 G5:1 | G5:1 D5:1 B4:1 G4:1 | C4:1 E4:1 G4:1 C5:1 | C5:1 G4:1 E4:1 C4:1 |"
            "C4:4 |"
            # Mini-song built on the C, F and G arpeggios.
            "C4:1 E4:1 G4:2 | A4:1 F4:1 C5:2 | B4:1 G4:1 D5:1 B4:1 | C5:4",
            f"{_rest(4)} |"
            "C3:1 E3:1 G3:1 C4:1 | C4:1 G3:1 E3:1 C3:1 | C3:1 E3:1 G3:1 C4:1 | C4:1 G3:1 E3:1 C3:1 |"
            "C3:1 E3:1 G3:1 C4:1 | C4:1 G3:1 E3:1 C3:1 | F3:1 A3:1 C4:1 F4:1 | F4:1 C4:1 A3:1 F3:1 |"
            "G3:1 B3:1 D4:1 G4:1 | G4:1 D4:1 B3:1 G3:1 | C3:1 E3:1 G3:1 C4:1 | C4:1 G3:1 E3:1 C3:1 |"
            "C3:4 | C3:4 | F3:4 | G3:4 | C3:4"),
    # 18. Hanon-style five-finger patterns in eighths: right, left, then together.
    _lesson(18, "Dedos ágiles", 2, 2, 60, "C",
            "C4:0.5 D4:0.5 E4:0.5 F4:0.5 G4:0.5 F4:0.5 E4:0.5 D4:0.5 |"
            "C4:0.5 D4:0.5 E4:0.5 F4:0.5 G4:0.5 F4:0.5 E4:0.5 D4:0.5 |"
            "C4:0.5 E4:0.5 D4:0.5 F4:0.5 E4:0.5 G4:0.5 F4:0.5 D4:0.5 | C4:4 |"
            f"{_rest(4)} |"
            "C4:0.5 D4:0.5 E4:0.5 F4:0.5 G4:0.5 F4:0.5 E4:0.5 D4:0.5 |"
            "C4:0.5 E4:0.5 D4:0.5 F4:0.5 E4:0.5 G4:0.5 F4:0.5 D4:0.5 |"
            "C4:0.5 D4:0.5 E4:0.5 F4:0.5 G4:0.5 F4:0.5 E4:0.5 D4:0.5 | C4:4 |"
            # Mini-song with a few eighths over long bass notes.
            "E4:1 F4:0.5 E4:0.5 D4:1 C4:1 | D4:1 E4:0.5 F4:0.5 G4:2 |"
            "G4:0.5 F4:0.5 E4:0.5 D4:0.5 E4:1 D4:1 | C4:4",
            f"{_rest(4)} |"
            "C3:0.5 D3:0.5 E3:0.5 F3:0.5 G3:0.5 F3:0.5 E3:0.5 D3:0.5 |"
            "C3:0.5 D3:0.5 E3:0.5 F3:0.5 G3:0.5 F3:0.5 E3:0.5 D3:0.5 |"
            "C3:0.5 E3:0.5 D3:0.5 F3:0.5 E3:0.5 G3:0.5 F3:0.5 D3:0.5 | C3:4 |"
            "C3:0.5 D3:0.5 E3:0.5 F3:0.5 G3:0.5 F3:0.5 E3:0.5 D3:0.5 |"
            "C3:0.5 E3:0.5 D3:0.5 F3:0.5 E3:0.5 G3:0.5 F3:0.5 D3:0.5 |"
            "C3:0.5 D3:0.5 E3:0.5 F3:0.5 G3:0.5 F3:0.5 E3:0.5 D3:0.5 | C3:4 |"
            "C3:4 | G3:4 | G3:4 | C3:4"),
    # 19. The same tune legato (joined) and staccato (short, bouncing).
    _lesson(19, "Picado y ligado", 2, 2, 66, "C",
            "C4:1 D4:1 E4:1 C4:1 | E4:1 F4:1 G4:2 | G4:1 F4:1 E4:1 D4:1 | C4:4 |"
            "C4:0.5 R:0.5 D4:0.5 R:0.5 E4:0.5 R:0.5 C4:0.5 R:0.5 |"
            "E4:0.5 R:0.5 F4:0.5 R:0.5 G4:0.5 R:1.5 |"
            "G4:0.5 R:0.5 F4:0.5 R:0.5 E4:0.5 R:0.5 D4:0.5 R:0.5 | C4:4 |"
            "C4:1 D4:1 E4:1 C4:1 | E4:1 F4:1 G4:2 | G4:1 F4:1 E4:1 D4:1 | C4:4 |"
            "C4:0.5 R:0.5 D4:0.5 R:0.5 E4:0.5 R:0.5 C4:0.5 R:0.5 |"
            "E4:0.5 R:0.5 F4:0.5 R:0.5 G4:0.5 R:1.5 |"
            "G4:0.5 R:0.5 F4:0.5 R:0.5 E4:0.5 R:0.5 D4:0.5 R:0.5 | C4:4",
            f"{_rest(8)} |"
            "C3:4 | C3:4 | G3:4 | C3:4 | C3:4 | C3:4 | G3:4 | C3:4"),
    # 20. A minor: right-hand arpeggio, left-hand broken chords, then a melody over them.
    #     La menor armónica (sol#): the E chord in the left hand uses G#3; the melody
    #     rests on B4 over it before the final A.
    _lesson(20, "Arpegios en La menor", 3, 2, 66, "Am",
            "A4:1 C5:1 E5:1 A5:1 | A5:1 E5:1 C5:1 A4:1 | A4:1 C5:1 E5:1 A5:1 | A5:1 E5:1 C5:1 A4:1 |"
            f"{_rest(4)} |"
            "E5:2 C5:2 | D5:2 A4:2 | B4:1 C5:1 D5:1 B4:1 | C5:2 A4:2 |"
            "E5:1 D5:1 C5:1 E5:1 | D5:1 C5:1 B4:1 D5:1 | B4:4 | A4:4",
            f"{_rest(4)} |"
            "A3:1 C4:1 E4:1 C4:1 | A3:1 D4:1 F4:1 D4:1 | G#3:1 B3:1 E4:1 B3:1 | A3:1 C4:1 E4:1 A3:1 |"
            "A3:1 C4:1 E4:1 C4:1 | A3:1 D4:1 F4:1 D4:1 | G#3:1 B3:1 E4:1 B3:1 | A3:1 C4:1 E4:1 C4:1 |"
            "A3:1 C4:1 E4:1 C4:1 | A3:1 D4:1 F4:1 D4:1 | G#3:1 B3:1 E4:1 B3:1 | A3+C4+E4:4"),

    # ── Bloque 6 · Juntándolo todo (public-domain melodies) ───────────────────
    # 21. «Estrellita» (traditional, "Ah! vous dirai-je, maman").
    _lesson(21, "Estrellita", 2, 2, 76, "C",
            "C4:1 C4:1 G4:1 G4:1 | A4:1 A4:1 G4:2 | F4:1 F4:1 E4:1 E4:1 | D4:1 D4:1 C4:2 |"
            "G4:1 G4:1 F4:1 F4:1 | E4:1 E4:1 D4:2 | G4:1 G4:1 F4:1 F4:1 | E4:1 E4:1 D4:2 |"
            "C4:1 C4:1 G4:1 G4:1 | A4:1 A4:1 G4:2 | F4:1 F4:1 E4:1 E4:1 | D4:1 D4:1 C4:2",
            "C3:4 | F3:2 C3:2 | F3:2 C3:2 | G3:2 C3:2 |"
            "C3:2 F3:2 | C3:2 G3:2 | C3:2 F3:2 | C3:2 G3:2 |"
            "C3:4 | F3:2 C3:2 | F3:2 C3:2 | G3:2 C3:2"),
    # 22. «Martinillo» (Frère Jacques, traditional) in G, twice: held bass, then moving bass.
    _lesson(22, "Martinillo", 2, 2, 76, "G",
            "G4:1 A4:1 B4:1 G4:1 | G4:1 A4:1 B4:1 G4:1 | B4:1 C5:1 D5:2 | B4:1 C5:1 D5:2 |"
            "D5:0.5 E5:0.5 D5:0.5 C5:0.5 B4:1 G4:1 | D5:0.5 E5:0.5 D5:0.5 C5:0.5 B4:1 G4:1 |"
            "G4:1 D4:1 G4:2 | G4:1 D4:1 G4:2 |"
            "G4:1 A4:1 B4:1 G4:1 | G4:1 A4:1 B4:1 G4:1 | B4:1 C5:1 D5:2 | B4:1 C5:1 D5:2 |"
            "D5:0.5 E5:0.5 D5:0.5 C5:0.5 B4:1 G4:1 | D5:0.5 E5:0.5 D5:0.5 C5:0.5 B4:1 G4:1 |"
            "G4:1 D4:1 G4:2 | G4:1 D4:1 G4:2",
            "G3:4 | G3:4 | G3:4 | G3:4 | G3:4 | G3:4 | G3:4 | G3:4 |"
            "G3:2 D3:2 | G3:2 D3:2 | G3:2 D3:2 | G3:2 D3:2 |"
            "G3:2 D3:2 | G3:2 D3:2 | G3:2 D3:2 | G3:4"),
    # 23. «Oda a la alegría» (Beethoven, 9th Symphony), main theme twice.
    _lesson(23, "Oda a la alegría", 2, 2, 76, "C",
            "E4:1 E4:1 F4:1 G4:1 | G4:1 F4:1 E4:1 D4:1 | C4:1 C4:1 D4:1 E4:1 | E4:1.5 D4:0.5 D4:2 |"
            "E4:1 E4:1 F4:1 G4:1 | G4:1 F4:1 E4:1 D4:1 | C4:1 C4:1 D4:1 E4:1 | D4:1.5 C4:0.5 C4:2 |"
            "E4:1 E4:1 F4:1 G4:1 | G4:1 F4:1 E4:1 D4:1 | C4:1 C4:1 D4:1 E4:1 | E4:1.5 D4:0.5 D4:2 |"
            "E4:1 E4:1 F4:1 G4:1 | G4:1 F4:1 E4:1 D4:1 | C4:1 C4:1 D4:1 E4:1 | D4:1.5 C4:0.5 C4:2",
            "C3:4 | G3:4 | C3:4 | G3:4 | C3:4 | G3:4 | C3:4 | G3:2 C3:2 |"
            f"{I_C}:4 | {V_C}:4 | {I_C}:4 | {V_C}:4 | {I_C}:4 | {V_C}:4 | {I_C}:4 | {V_C}:2 {I_C}:2"),
    # 24. «Minueto en Sol» (Petzold, from the Anna Magdalena Bach notebook), simplified bass.
    _lesson(24, "Minueto en Sol", 3, 2, 72, "G",
            "D5:1 G4:0.5 A4:0.5 B4:0.5 C5:0.5 | D5:1 G4:1 G4:1 |"
            "E5:1 C5:0.5 D5:0.5 E5:0.5 F#5:0.5 | G5:1 G4:1 G4:1 |"
            "C5:1 D5:0.5 C5:0.5 B4:0.5 A4:0.5 | B4:1 C5:0.5 B4:0.5 A4:0.5 G4:0.5 |"
            "F#4:1 G4:0.5 A4:0.5 B4:0.5 G4:0.5 | A4:3 |"
            "D5:1 G4:0.5 A4:0.5 B4:0.5 C5:0.5 | D5:1 G4:1 G4:1 |"
            "E5:1 C5:0.5 D5:0.5 E5:0.5 F#5:0.5 | G5:1 G4:1 G4:1 |"
            "C5:1 D5:0.5 C5:0.5 B4:0.5 A4:0.5 | B4:1 C5:0.5 B4:0.5 A4:0.5 G4:0.5 |"
            "A4:1 B4:0.5 A4:0.5 G4:0.5 F#4:0.5 | G4:3",
            "G3:3 | B3:3 | C4:3 | B3:3 | A3:3 | G3:3 | D4:3 | D3:3 |"
            "G3:3 | B3:3 | C4:3 | B3:3 | A3:3 | G3:3 | D3:3 | G3:3",
            meter=(3, 4)),
]
