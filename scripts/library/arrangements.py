"""Own piano arrangements of public-domain melodies (traditional, or authors dead 80+ years).

Every entry is a melody plus chords (see ``arranger.py``); ``versions`` lists the difficulty
levels to write: (suffix, level, left-hand style, tempo). ``left`` replaces the automatic
left hand. ``loops`` repeats the whole piece.
"""
NAVIDAD, MISTERIO = "Navidad", "Misterio"
CLASICA, INFANTIL = "Clásica", "Tradicional e infantil"

ARRANGEMENTS = []


def _add(title, composer, genre, meter, key, melody, chords, versions, transpose=0, left=None, loops=1):
    ARRANGEMENTS.append(dict(title=title, composer=composer, genre=genre, meter=meter, key=key,
                             melody=melody, chords=chords, versions=versions,
                             transpose=transpose, left=left, loops=loops))


def _two(slow, fast, style="march"):
    return [(" (fácil)", 1, "bass", slow), ("", 2, style, fast)]


ES = "Tradicional española"
CAT = "Tradicional catalana"

# ------------------------------------------------------------------ Navidad
_add("Campana sobre campana", ES, NAVIDAD, (4, 4), "G",
     "G4:1 G4:0.5 G4:0.5 G4:1 F#4:0.5 G4:0.5 | A4:1.5 F#4:0.5 D4:2 | A4:1 A4:0.5 B4:0.5 C5:1 B4:0.5 A4:0.5 | B4:1.5 A4:0.5 G4:2 |"
     "G4:1 G4:0.5 G4:0.5 G4:1 F#4:0.5 G4:0.5 | A4:1.5 F#4:0.5 D4:2 | A4:1 A4:0.5 B4:0.5 C5:1 B4:0.5 A4:0.5 | G4:1.5 B4:0.5 D5:1.5 D5:0.5 |"
     "E5:0.5 D5:0.5 C5:0.5 E5:0.5 D5:1.5 D5:0.5 | E5:0.5 D5:0.5 E5:0.5 F#5:0.5 G5:0.5 D5:0.5 B4:0.5 E5:0.5 | D5:0.5 C5:0.5 B4:0.5 A4:0.5 G4:2 |"
     "B4:1.5 C5:0.5 B4:0.5 A4:0.5 G4:1 | D5:1.5 E5:0.5 D5:0.5 C5:0.5 B4:1 | D5:1.5 D5:0.5 C#5:1.5 A4:0.5 | D5:1.5 C5:0.5 B4:0.5 A4:0.5 G4:1 |"
     "B4:1.5 C5:0.5 B4:0.5 A4:0.5 G4:1 | D5:1.5 E5:0.5 D5:0.5 C5:0.5 B4:1 | D5:1.5 D5:0.5 C#5:1.5 A4:0.5 | D5:1.5 C5:0.5 B4:0.5 A4:0.5 G4:0.5 B4:0.5 |"
     "D5:1.5 D5:0.5 E5:0.5 D5:0.5 C5:0.5 E5:0.5 | D5:1.5 D5:0.5 E5:0.5 D5:0.5 E5:0.5 F#5:0.5 | G5:0.5 D5:0.5 B4:0.5 E5:0.5 D5:0.5 C5:0.5 B4:0.5 A4:0.5 | G4:4",
     "G | D7 | D7 | G | G | D7 | D7 | G | C G | C G | D7 G | G | G | D A7 | D7 G | G | G | D A7 | D7 G | G C | G C | G D7 | G",
     _two(84, 108))
_add("Los peces en el río", ES, NAVIDAD, (2, 4), "Am",
     "G5:1 G5:0.5 G5:0.5 | G5:1 F#5:0.5 E5:0.5 | F#5:0.5 E5:0.5 F#5:0.5 D#5:0.5 | B4:2 |"
     "A5:1 A5:0.5 A5:0.5 | A5:1 G5:0.5 F#5:0.5 | G5:0.5 F#5:0.5 G5:0.5 F#5:0.5 | E5:2 |"
     "G5:1 G5:0.5 G5:0.5 | G5:1 F#5:0.5 E5:0.5 | F#5:0.5 E5:0.5 F#5:0.5 D#5:0.5 | B4:2 |"
     "A5:1 A5:0.5 A5:0.5 | A5:1 G5:0.5 F#5:0.5 | G5:0.5 F#5:0.5 G5:0.5 F#5:0.5 | E5:1.5 E5:0.25 F#5:0.25 |"
     "G5:0.5 G5:0.5 G5:0.5 G5:0.5 | G5:1 G5:0.5 G5:0.5 | A5:0.5 G5:0.5 A5:0.5 G5:0.5 | F#5:0.5 F#5:1 F#5:0.25 G5:0.25 |"
     "A5:0.5 G5:0.5 A5:0.5 G5:0.5 | F#5:1 F#5:0.5 E5:0.5 | D#5:0.5 E5:0.5 F#5:0.5 G5:0.5 | E5:0.5 E5:1.5 |"
     "G5:1 G5:0.5 G5:0.5 | G5:1 G5:0.5 G5:0.5 | A5:0.5 G5:0.5 A5:0.5 G5:0.5 | F#5:1.5 F#5:0.25 G5:0.25 |"
     "A5:0.5 G5:0.5 A5:0.5 G5:0.5 | F#5:1 F#5:0.5 E5:0.5 | D#5:0.5 E5:0.5 F#5:0.5 G5:0.5 | E5:2",
     "Em | Em | B7 | B7 | B7 | B7 | Em | Em | Em | Em | B7 | B7 | B7 | B7 | Em | Em |"
     "Em | Em | Em | B7 | B7 | B7 | B7 | Em | Em | Em | Em | B7 | B7 | B7 | B7 | Em",
     _two(72, 92), transpose=-7)
_ANDE = ("C4:0.5 C4:0.5 C4:0.5 D4:0.5 | E4:0.5 E4:1 R:0.5 | G4:0.5 G4:0.5 G4:0.5 G4:0.5 | F4:0.5 D4:1 R:0.5 |"
         "F4:0.5 F4:0.5 E4:0.5 F4:0.5 | G4:0.5 A4:0.5 G4:0.5 F4:0.5 | E4:1 D4:1 | D4:0.5 C4:1 R:0.5")
_ANDE_CH = "C | C | C | G7 | G7 | G7 | C G7 | C"
_add("La Marimorena", ES, NAVIDAD, (2, 4), "C",
     f"{_ANDE} | {_ANDE} |"
     "R:1 G4:0.5 C5:0.5 | C5:0.5 C5:0.5 C5:0.5 B4:0.5 | D5:0.5 C5:0.5 A4:0.5 B4:0.5 | C5:0.5 D5:0.5 C5:0.5 B4:0.5 |"
     "A4:0.5 G4:0.5 G4:0.5 C5:0.5 | B4:0.5 A4:0.5 B4:0.5 A4:0.5 | G4:0.5 A4:0.5 G4:0.5 G4:0.5 | G4:0.5 G4:0.5 F4:0.5 E4:0.5 |"
     f"D4:0.5 C4:0.5 R:1 | {_ANDE} | {_ANDE}",
     f"{_ANDE_CH} | {_ANDE_CH} | C | C | C | C | C | G7 | G7 | G7 | C | {_ANDE_CH} | {_ANDE_CH}", _two(76, 100))
_BURRA = ("F4:1 F4:1 F4:1 | F4:2 A4:1 | C5:1 Bb4:1 A4:1 | G4:1 G4:0.5 F4:0.5 E4:0.5 F4:0.5 | G4:0.5 A4:0.5 G4:0.5 F4:0.5 E4:0.5 F4:0.5 |"
          "G4:1 G4:0.5 F4:0.5 E4:0.5 F4:0.5 | G4:0.5 A4:0.5 G4:0.5 F4:0.5 E4:0.5 F4:0.5 | G4:3 | R:2 G4:1 | A4:1 Bb4:1 D5:1 | C5:2 Bb4:1 | A4:2 G4:1")
_MARIA = ("C5:1 C5:1 G4:1 | A4:1 R:1 A4:0.5 Bb4:0.5 | C5:1 C5:1 G4:1 | A4:1 R:1 F4:0.5 F4:0.5 |"
          "Bb4:1 Bb4:1 G4:1 | A4:1 A4:1 F4:1 | G4:1 G4:1 E4:1")
_BURRA_CH = "F | F | F | C | C | C | C | C | C | C7 | C7 | F | F"
_add("Hacia Belén va una burra", ES, NAVIDAD, (3, 4), "F",
     f"R:2 C4:1 | {_BURRA} | F4:1 R:1 C4:1 | {_BURRA} | F4:1 R:1 A4:0.5 Bb4:0.5 | {_MARIA} | F4:1 R:1 A4:0.5 Bb4:0.5 | {_MARIA} | F4:3",
     f"- | {_BURRA_CH} | {_BURRA_CH} | C | F | C | F | Bb | F | C | F | C | F | C | F | Bb | F | C | F",
     _two(120, 160, "waltz"))
_FUM = "A4:0.75 G#4:0.25 A4:0.5 C5:0.5 | B4:0.5 A4:0.5 G#4:0.5 E4:0.5 | A4:1 G#4:1"
_add("Fum, fum, fum", CAT, NAVIDAD, (2, 4), "Am",
     f"{_FUM} | A4:2 | {_FUM} | A4:1.5 A4:0.25 B4:0.25 | C5:0.5 C5:0.5 B4:0.5 B4:0.5 | C5:0.5 G4:0.5 G4:0.5 G4:0.5 |"
     "C5:0.5 C5:0.5 B4:0.5 B4:0.5 | C5:1.5 B4:0.25 C5:0.25 | D5:0.75 C5:0.25 B4:0.5 A4:0.5 | G#4:0.5 E4:0.5 A4:0.5 G#4:0.5 |"
     "A4:0.5 C5:0.5 B4:0.5 A4:0.5 | G#4:0.5 E4:0.5 A4:1 | G#4:1 A4:1",
     "Am | E7 | Am E7 | Am | Am | E7 | Am E7 | Am | C G | C | C G | C | Dm | E7 | Am | E7 Am | E7 Am",
     _two(72, 96), loops=2)
_NANA = ("D4:1 D4:0.5 E4:0.5 F4:0.5 G4:0.5 | A4:1 A4:0.5 A4:0.5 Bb4:0.5 G4:0.5 | A4:1 A4:0.5 A4:0.5 Bb4:0.5 G4:0.5 | D5:1 A4:2 |"
         "G4:1 A4:0.5 Bb4:0.5 C5:0.5 Bb4:0.5 | A4:0.5 G4:0.5 F4:0.5 G4:0.5 A4:0.5 F4:0.5 | G4:0.5 F4:0.5 E4:0.5 F4:0.5 G4:0.5 E4:0.5 | F4:0.5 E4:0.5 D4:2")
_NANB = "F#4:0.5 A4:0.5 D5:1 C#5:0.5 B4:0.5 | C#5:1 A4:2 | B4:1 A4:1.5 G4:0.5 | F#4:0.5 G4:0.5 A4:2"
_NANC = ("Bb4:1 Bb4:0.5 Bb4:0.5 Bb4:0.5 Bb4:0.5 | A4:1 A4:2 | G4:1 G4:1 G4:1 | F#4:0.5 G4:0.5 A4:2 |"
         "G4:1 G4:0.5 G4:0.5 G4:0.5 G4:0.5 | F#4:1 F#4:2 | E4:1 E4:1 E4:1 | F#4:0.5 E4:0.5 D4:2")
_NANA_CH = "Dm | Dm | Dm | Dm | Gm | Dm | A7 | Dm"
_NANC_CH = "Gm | D | Gm | D | Em | D | A7 | D"
_add("A la nanita nana", "José Ramón Gomis", NAVIDAD, (3, 4), "Dm",
     f"{_NANA} | {_NANA} | {_NANB} | {_NANB} | {_NANC} | {_NANC}",
     f"{_NANA_CH} | {_NANA_CH} | D | A | G | D | D | A | G | D | {_NANC_CH} | {_NANC_CH}",
     [(" (fácil)", 2, "bass", 84), ("", 3, "arp", 96)])
_REY = "C4:1.75 D4:0.25 Eb4:0.75 D4:0.25 Eb4:0.75 C4:0.25 | G4:1.75 Eb4:0.25 F4:1 G4:1"
_REYF = "Eb4:1 D4:0.75 C4:0.25 D4:1 Eb4:1 | F4:1.75 Eb4:0.25 F4:1 G4:1"
_add("Marcha de los Reyes Magos", "Tradicional provenzal", NAVIDAD, (4, 4), "Am",
     f"R:2 C4:1 G3:1 | {_REY} | Ab4:0.5 G4:0.5 F4:0.5 Eb4:0.5 D4:1 G4:1 | F4:0.5 Eb4:0.5 D4:0.5 Eb4:0.5 C4:1 G3:1 |"
     f"{_REY} | Ab4:0.5 G4:0.5 F4:0.5 Eb4:0.5 Eb4:1 D4:1 | C4:1.75 D4:0.25 D4:1 D4:1 | {_REYF} |"
     "C4:1 D4:0.5 Eb4:0.5 F4:0.5 Eb4:0.5 D4:0.5 C4:0.5 | C4:0.5 B3:0.5 G3:0.75 D4:0.25 D4:1 D4:1 |"
     f"{_REYF} | Ab4:0.5 G4:0.5 F4:0.5 Eb4:0.5 Eb4:1 D4:1 | C4:4",
     "- | Cm | Cm | Fm G | G Cm | Cm | Cm | Fm G | Cm G | Cm G | Fm | Cm | G | Cm G | Fm | Fm G | Cm",
     [(" (fácil)", 2, "bass", 80), ("", 3, "march", 104)], transpose=9)
_add("Noche de paz", "Franz Xaver Gruber", NAVIDAD, (3, 4), "C",
     "G4:1.5 A4:0.5 G4:1 | E4:3 | G4:1.5 A4:0.5 G4:1 | E4:3 | D5:2 D5:1 | B4:3 | C5:2 C5:1 | G4:3 |"
     "A4:2 A4:1 | C5:1.5 B4:0.5 A4:1 | G4:1.5 A4:0.5 G4:1 | E4:3 | A4:2 A4:1 | C5:1.5 B4:0.5 A4:1 | G4:1.5 A4:0.5 G4:1 | E4:3 |"
     "D5:2 D5:1 | F5:1.5 D5:0.5 B4:1 | C5:3 | E5:3 | C5:1.5 G4:0.5 E4:1 | G4:1.5 F4:0.5 D4:1 | C4:3 | C4:3",
     "C | C | C | C | G7 | G7 | C | C | F | F | C | C | F | F | C | C | G7 | G7 | C | C | C | G7 | C | C",
     [(" (fácil)", 1, "bass", 84), ("", 3, "arp", 92)])
_add("Adeste fideles", "John Francis Wade", NAVIDAD, (4, 4), "G",
     "R:3 G4:1 | G4:2 D4:1 G4:1 | A4:2 D4:2 | B4:1 A4:1 B4:1 C5:1 | B4:2 A4:1 G4:1 | G4:2 F#4:1 E4:1 | F#4:1 G4:1 A4:1 B4:1 |"
     "F#4:2 E4:1.5 D4:0.5 | D4:4 | D5:2 C5:1 B4:1 | C5:2 B4:2 | A4:1 B4:1 G4:1 A4:1 | F#4:2 D4:1 G4:1 | G4:1 F#4:1 G4:1 A4:1 |"
     "G4:2 D4:1 B4:1 | B4:1 A4:1 B4:1 C5:1 | B4:2 A4:1 B4:1 | C5:1 B4:1 A4:1 G4:1 | F#4:2 G4:1 C5:1 | B4:2 A4:1.5 G4:0.5 | G4:4",
     "- | G | D | G | G D | Em A7 | D | D A7 | D | G | C G | D Em | D G | G | G | G | G D | Am G D Em | D | G D7 | G", _two(80, 100))
_JV = "G4:1 E5:1 D5:1 C5:1"
_JC = ("E5:1 E5:1 E5:2 | E5:1 E5:1 E5:2 | E5:1 G5:1 C5:1.5 D5:0.5 | E5:4 | F5:1 F5:1 F5:1.5 F5:0.5 | F5:1 E5:1 E5:1 E5:0.5 E5:0.5")
_add("Jingle Bells", "James Lord Pierpont", NAVIDAD, (4, 4), "C",
     f"{_JV} | G4:4 | {_JV} | A4:4 | A4:1 F5:1 E5:1 D5:1 | B4:4 | G5:1 G5:1 F5:1 D5:1 | E5:4 |"
     f"{_JV} | G4:4 | {_JV} | A4:3 A4:1 | A4:1 F5:1 E5:1 D5:1 | G5:1 G5:1 G5:1 G5:1 | A5:1 G5:1 F5:1 D5:1 | C5:2 G5:2 |"
     f"{_JC} | E5:1 D5:1 D5:1 E5:1 | D5:2 G5:2 | {_JC} | G5:1 G5:1 F5:1 D5:1 | C5:4",
     "C | C | C | F | F | G7 | G7 | C | C | C | C | F | F | G7 | G7 | C G7 |"
     "C | C | C | C | F | C | D7 | G7 | C | C | C | C | F | C | G7 | C", _two(112, 160))
_add("We Wish You a Merry Christmas", "Tradicional inglesa", NAVIDAD, (3, 4), "G",
     "R:2 D4:1 | G4:1 G4:0.5 A4:0.5 G4:0.5 F#4:0.5 | E4:1 E4:1 E4:1 | A4:1 A4:0.5 B4:0.5 A4:0.5 G4:0.5 | F#4:1 D4:1 D4:1 |"
     "B4:1 B4:0.5 C5:0.5 B4:0.5 A4:0.5 | G4:1 E4:1 D4:0.5 D4:0.5 | E4:1 A4:1 F#4:1 | G4:2 D4:1 | G4:1 G4:1 G4:1 | F#4:2 F#4:1 |"
     "G4:1 F#4:1 E4:1 | D4:2 A4:1 | B4:1 A4:1 G4:1 | D5:1 D4:1 D4:0.5 D4:0.5 | E4:1 A4:1 F#4:1 | G4:3",
     "- | G | C | A7 | D | B7 | Em | D7 | G | G | D | A7 | D | G | G | D7 | G", _two(116, 160, "waltz"), loops=2)
_BELL = "Bb4:1 A4:0.5 Bb4:0.5 G4:1"
_BELLH = "D5:1 C5:0.5 D5:0.5 Bb4:1"
_RUN = "D4:0.5 E4:0.5 F#4:0.5 G4:0.5 A4:0.5 Bb4:0.5 | C5:0.5 D5:0.5 C5:1 Bb4:1"
_add("Carol of the Bells", "Mykola Leontovych", NAVIDAD, (3, 4), "Gm",
     " | ".join([_BELL] * 16 + [_BELLH] * 4) + " |"
     "G5:1 G5:0.5 G5:0.5 F5:0.5 Eb5:0.5 | D5:1 D5:0.5 D5:0.5 C5:0.5 Bb4:0.5 | C5:1 C5:0.5 C5:0.5 D5:0.5 C5:0.5 | G4:1 G4:0.5 G4:0.5 G4:1 |"
     f"{_RUN} | {_RUN} | " + " | ".join([_BELL] * 9) + " | G4:3",
     "", [("", 3, None, 152)],
     left=" | ".join(["R:3"] * 4 + ["G3:3", "F3:3", "Eb3:3", "D3:3"] * 2 + ["Eb3+G3:3", "D3+F3:3", "C3+Eb3:3", "G2+D3:3"]
                     + ["G3:3", "F3:3", "Eb3:3", "D3:3", "C3+Eb3:3", "G2+D3:3", "Eb3+G3:3", "G2+D3:3",
                        "D3:3", "D3+F#3:3", "D3:3", "D3+F#3:3"]
                     + ["G3:3", "F3:3", "Eb3:3", "D3:3"] * 2 + ["G2+D3:3", "G2:3"]))
_add("Al mundo gozo (Joy to the World)", "Lowell Mason", NAVIDAD, (2, 4), "C",
     "C5:1 B4:0.75 A4:0.25 | G4:1.5 F4:0.5 | E4:1 D4:1 | C4:1.5 G4:0.5 | A4:1.5 A4:0.5 | B4:1.5 B4:0.5 | C5:2 | R:1.5 C5:0.5 |"
     "C5:0.5 B4:0.5 A4:0.5 G4:0.5 | G4:0.75 F4:0.25 E4:0.5 C5:0.5 | C5:0.5 B4:0.5 A4:0.5 G4:0.5 | G4:0.75 F4:0.25 E4:0.5 E4:0.5 |"
     "E4:0.5 E4:0.5 E4:0.5 E4:0.25 F4:0.25 | G4:1.5 F4:0.25 E4:0.25 | D4:0.5 D4:0.5 D4:0.5 D4:0.25 E4:0.25 | F4:1.5 E4:0.25 D4:0.25 |"
     "C4:0.5 C5:1 A4:0.5 | G4:0.75 F4:0.25 E4:0.5 F4:0.5 | E4:1 D4:1 | C4:2",
     "C | C | C G7 | C | F | G7 | C | C | C | C | C | C | C | C | G7 | G7 | C F | C | C G7 | C", _two(72, 92), loops=2)
_FALA = "D4:0.5 E4:0.5 F4:0.5 D4:0.5 E4:1.5 D4:0.5 | C4:1 B3:1 C4:2"
_HALL = "G4:1.5 F4:0.5 E4:1 D4:1 | C4:1 D4:1 E4:1 C4:1"
_add("Deck the Halls", "Tradicional galesa", NAVIDAD, (4, 4), "C",
     f"{_HALL} | {_FALA} | {_HALL} | {_FALA} | D4:1.5 E4:0.5 F4:1 D4:1 | E4:1.5 F4:0.5 G4:1 D4:1 |"
     f"E4:0.5 F#4:0.5 G4:1 A4:0.5 B4:0.5 C5:1 | B4:1 A4:1 G4:2 | {_HALL} | A4:0.5 A4:0.5 A4:0.5 A4:0.5 G4:1.5 F4:0.5 | E4:1 D4:1 C4:2",
     "C | C | G7 C | G7 C | C | C | G7 C | G7 C | G7 | C | C D7 | D7 G | C | C | F C | G7 C", _two(104, 144))
_TAN = "G4:0.75 G4:0.25 G4:1 A4:1 | B4:0.75 B4:0.25 B4:1.5 B4:0.5 | A4:0.5 B4:0.5 C5:1 F#4:1"
_add("Oh, árbol de Navidad (O Tannenbaum)", "Tradicional alemana", NAVIDAD, (3, 4), "G",
     f"R:2.5 D4:0.5 | {_TAN} | A4:1 G4:1.5 D4:0.5 | {_TAN} | A4:1 G4:1.5 D5:0.5 |"
     "D5:0.5 B4:0.5 E5:1.5 D5:0.5 | D5:0.5 C5:0.5 C5:1.5 C5:0.5 | C5:0.5 A4:0.5 D5:1.5 C5:0.5 | C5:0.5 B4:0.5 B4:1.5 D4:0.5 |"
     f"{_TAN} | A4:1 G4:2",
     "- | G | G | D7 | G | G | G | D7 | G | G | D7 | D7 | G | G | G | D7 | G", _two(84, 104, "waltz"))
_ANG = "A4:1 A4:1 A4:1 C5:1 | C5:1.5 Bb4:0.5 A4:2 | A4:1 G4:1 A4:1 C5:1 | A4:1.5 G4:0.5 F4:2"
_GLO = "C5:2 D5:0.5 C5:0.5 Bb4:0.5 A4:0.5 | Bb4:2 C5:0.5 Bb4:0.5 A4:0.5 G4:0.5 | A4:2 Bb4:0.5 A4:0.5 G4:0.5 F4:0.5 | G4:1.5 G4:0.5 C4:2"
_add("Gloria in excelsis Deo (Ángeles cantando están)", "Tradicional francesa", NAVIDAD, (4, 4), "F",
     f"{_ANG} | {_ANG} | {_GLO} | F4:1 G4:1 A4:1 Bb4:1 | A4:2 G4:2 | {_GLO} | F4:1 G4:1 A4:1 Bb4:1 | A4:2 G4:2 | F4:4",
     "F | C7 F | F | C7 F | F | C7 F | F | C7 F | F | Gm | F | C | F | F C | F | Gm | F | C | F | F C | F", _two(88, 112))
_NOEL = "C4:1.5 D4:0.5 E4:0.5 F4:0.5 | G4:2 A4:0.5 B4:0.5 | C5:1 B4:1 A4:1 | G4:2 A4:0.5 B4:0.5 | C5:1 B4:1 A4:1 | G4:1 A4:1 B4:1 | C5:1 G4:1 F4:1 | E4:2 E4:0.5 D4:0.5"
_NOEL_CH = "C | C | F | C | F | C | C | C"
_add("La primera Navidad (The First Noel)", "Tradicional inglesa", NAVIDAD, (3, 4), "C",
     f"R:2 E4:0.5 D4:0.5 | {_NOEL} | {_NOEL} | C4:1.5 D4:0.5 E4:0.5 F4:0.5 | G4:2 C5:0.5 B4:0.5 | A4:2 A4:1 | G4:3 |"
     "C5:1 B4:1 A4:1 | G4:1 A4:1 B4:1 | C5:1 G4:1 F4:1 | E4:3",
     f"- | {_NOEL_CH} | {_NOEL_CH} | C | C | F | C | F | C | C | C", _two(92, 108, "waltz"))
_REST = "E4:1 B4:1 B4:1 A4:1 | G4:1 F#4:1 E4:1 D4:1 | E4:1 F#4:1 G4:1 A4:1"
_add("God Rest Ye Merry, Gentlemen", "Tradicional inglesa", NAVIDAD, (4, 4), "Em",
     f"R:3 E4:1 | {_REST} | B4:3 E4:1 | {_REST} | B4:3 B4:1 | C5:1 A4:1 B4:1 C5:1 | D5:1 E5:1 B4:1 A4:1 | G4:1 E4:1 F#4:1 G4:1 |"
     "A4:2 G4:1 A4:1 | B4:2 C5:1 B4:1 | B4:1 A4:1 G4:1 F#4:1 | E4:2 G4:0.5 F#4:0.5 E4:1 | A4:2 G4:1 A4:1 | B4:1 C5:1 D5:1 E5:1 | B4:1 A4:1 G4:1 F#4:1 | E4:4",
     "- | Em | Em | Em | B7 | Em | Em | Em | B7 | Am | G | Em | D | G | Em B7 | Em | D | G | Em B7 | Em", _two(96, 132))
_add("Venid, pastorcillos (Ihr Kinderlein, kommet)", "Johann A. P. Schulz", NAVIDAD, (2, 4), "D",
     "R:1.5 A4:0.5 | A4:1 F#4:0.5 A4:0.5 | A4:1 F#4:0.5 A4:0.5 | G4:1 E4:0.5 G4:0.5 | F#4:1 R:0.5 A4:0.5 |"
     "A4:1 F#4:0.5 A4:0.5 | A4:1 F#4:0.5 A4:0.5 | G4:1 E4:0.5 G4:0.5 | F#4:1 R:0.5 F#4:0.5 |"
     "E4:1 E4:0.5 E4:0.5 | G4:1 G4:0.5 G4:0.5 | F#4:1 F#4:0.5 F#4:0.5 | B4:1 R:0.5 B4:0.5 |"
     "A4:1 A4:0.5 A4:0.5 | D5:1 A4:0.5 F#4:0.5 | G4:1 E4:0.5 C#4:0.5 | D4:2",
     "- | D | D | A7 | D | D | D | A7 | D | A7 | A7 | D | G | D | D | A7 | D", _two(66, 84), loops=2)

# ------------------------------------------------------------------ Misterio
_GRN = "C5:2 D5:1 | E5:1.5 F5:0.5 E5:1 | D5:2 B4:1 | G4:1.5 A4:0.5 B4:1"
_GRE = "C5:1.5 B4:0.5 A4:1 | G#4:1.5 F#4:0.5 G#4:1 | A4:3"
_GRB = "G5:3 | G5:1.5 F#5:0.5 E5:1 | D5:2 B4:1 | G4:1.5 A4:0.5 B4:1"
_GRH = "C5:2 A4:1 | A4:1.5 G#4:0.5 A4:1 | B4:2 G#4:1"
_add("Greensleeves", "Tradicional inglesa", MISTERIO, (3, 4), "Am",
     f"R:2 A4:1 | {_GRN} | {_GRH} | E4:2 A4:1 | {_GRN} | {_GRE} | A4:3 | {_GRB} | {_GRH} | E4:3 | {_GRB} | {_GRE} | A4:3",
     "- | Am | C | G | G | Am | Am | E7 | E7 | Am | C | G | G | Am | E7 | Am | Am |"
     "C | C | G | G | Am | Am | E7 | E7 | C | C | G | G | Am | E7 | Am | Am",
     [(" (fácil)", 2, "bass", 100), ("", 3, "arp", 116)])
_MK = "A3:0.5 B3:0.5 C4:0.5 D4:0.5 E4:0.5 C4:0.5 E4:1 | D#4:0.5 B3:0.5 D#4:1 D4:0.5 Bb3:0.5 D4:1 | A3:0.5 B3:0.5 C4:0.5 D4:0.5 E4:0.5 C4:0.5 E4:0.5 A4:0.5 | G4:0.5 E4:0.5 C4:0.5 E4:0.5 G4:2"
_MKU = "E4:0.5 F#4:0.5 G#4:0.5 A4:0.5 B4:0.5 G#4:0.5 B4:1 | C5:0.5 G#4:0.5 C5:1 B4:0.5 G#4:0.5 B4:1 | E4:0.5 F#4:0.5 G#4:0.5 A4:0.5 B4:0.5 G#4:0.5 B4:1 | C5:0.5 G#4:0.5 C5:1 B4:2"
_MKH = _MK.replace("4:", "5:").replace("3:", "4:")
_add("En la gruta del rey de la montaña (arreglo)", "Edvard Grieg", MISTERIO, (4, 4), "Am",
     f"{_MKH} | {_MKH} | {_MKU.replace('5:', '6:').replace('4:', '5:')} | {_MKH} | {_MKH} | A5:1 R:1 A5:1 R:1 | A4:4", "",
     [(" - fácil", 2, None, 104), ("", 3, None, 144)],
     left=" | ".join(["A2:1 E3:1 A2:1 E3:1", "B2:1 F#3:1 Bb2:1 F3:1", "A2:1 E3:1 A2:1 E3:1", "C3:1 G3:1 C3:1 G3:1"] * 2
                     + ["E3:1 B3:1 E3:1 B3:1"] * 4
                     + ["A2:1 E3:1 A2:1 E3:1", "B2:1 F#3:1 Bb2:1 F3:1", "A2:1 E3:1 A2:1 E3:1", "C3:1 G3:1 C3:1 G3:1"] * 2
                     + ["A2+E3:1 R:1 A2+E3:1 R:1", "A2+E3:4"]))
_DM = ("G4:1 G4:0.5 Bb4:0.5 G4:0.5 A4:0.5 | Bb4:1 A4:0.5 Bb4:0.5 G4:0.5 Bb4:0.5 | A4:0.5 G4:0.5 G4:0.5 Bb4:0.5 G4:0.5 A4:0.5 | Bb4:1 A4:0.5 Bb4:0.5 G4:0.5 Bb4:0.5 |"
       "Ab4:1 Ab4:0.5 C5:0.5 Ab4:0.5 Bb4:0.5 | C5:1 Bb4:0.5 C5:0.5 Ab4:0.5 C5:0.5 | Bb4:0.5 Ab4:0.5 Ab4:0.5 C5:0.5 Ab4:0.5 Bb4:0.5 | C5:1 Ab4:0.5 C5:0.5 Bb4:0.5 Ab4:0.5")
_DM2 = "G4:2 G4:1 | F4:2 F4:1 | E4:2 E4:1 | Eb4:2 Eb4:1"
_add("Danza macabra (arreglo)", "Camille Saint-Saëns", MISTERIO, (3, 4), "Gm",
     f"D5:3 | D5:3 | D5:3 | D5:3 | A4+Eb5:2 A4+Eb5:1 | A4+Eb5:2 A4+Eb5:1 | A4+D5:3 | {_DM} | {_DM} | G4:2 D4:1 |"
     f"{_DM2} | D4:1 E4:1 G4:1 | F#4:1 E4:1 D4:1 | E4:2 E4:1 | F#4:2 D4:1 | {_DM2} | D4:1 G4:1 Bb4:1 | A4:1 F#4:1 D4:1 | F#4:2 E4:1 | D4:3 | {_DM} | G4:3",
     "- | - | - | - | - | - | D | Gm | Gm | Gm | Gm | Ab | Ab | Ab | Ab | Gm | Gm | Gm | Gm | Ab | Ab | Ab | Ab | Gm |"
     "Gm | Dm | C | Cm | Gm | D | A7 | D | Gm | Dm | C | Cm | Gm | D | D | D | Gm | Gm | Gm | Gm | Ab | Ab | Ab | Ab | Gm",
     [(" - fácil", 3, "bass", 138), ("", 4, "waltz", 190)])
_FMA = "Bb4:1 Bb4:0.75 Bb4:0.25 Bb4:2 | Db5:0.75 C5:0.25 C5:0.75 Bb4:0.25 Bb4:0.75 A4:0.25 Bb4:1"
_add("Marcha fúnebre (tema)", "Frédéric Chopin", MISTERIO, (4, 4), "Am",
     f"R:4 | R:4 | {_FMA} | {_FMA} | {_FMA.replace('5:', '6:').replace('4:', '5:')} | {_FMA} | Bb4:4", "",
     [("", 1, None, 60)], transpose=-1,
     left=" | ".join(["A2+E3:1 C3+F3:1 A2+E3:1 C3+F3:1"] * 10 + ["A2+E3:4"]))
_SWN = "F#5:2 B4:0.5 C#5:0.5 D5:0.5 E5:0.5 | F#5:1.5 D5:0.5 F#5:1.5 D5:0.5 | F#5:1.5 B4:0.5 D5:0.5 B4:0.5 G4:0.5 D5:0.5"
_SWB = "C#5:1 D5:1 E5:1 F#5:0.5 G5:0.5 | A5:1.5 G5:0.5 F#5:1 G5:0.5 A5:0.5 | B5:1.5 A5:0.5 G5:1 A5:0.5 B5:0.5 | C#6:1.5 B5:0.5 F#5:0.5 D5:0.5 C#5:0.5 B4:0.5"
_add("El lago de los cisnes (tema)", "Piotr Ilich Chaikovski", MISTERIO, (4, 4), "Am",
     f"{_SWN} | B4:2.5 E5:0.5 D5:0.5 C#5:0.5 | {_SWN} | B4:4 | {_SWB} | {_SWN} | B4:4",
     "Bm | Bm | Bm G | Bm | Bm | Bm | Bm G | Bm | A | D | G | F#m Bm | Bm | Bm | Bm G | Bm",
     [(" (fácil)", 2, "bass", 72), ("", 3, "arp", 84)], transpose=-2)
_APR = "G4:1 Bb4:0.5"
_add("El aprendiz de brujo (tema)", "Paul Dukas", MISTERIO, (3, 8), "Am",
     "F5:1.5 | C6:1.5 | C5:0.5 D5:0.5 E5:0.5 | F5:1 Ab5:0.5 | F5:1 Ab5:0.5 | G5:0.5 F5:0.5 E5:0.5 | F5:1 Ab5:0.5 | F5:1 Ab5:0.5 | G5:0.5 F5:0.5 E5:0.5 |"
     "F5:1 Ab5:0.5 | F5:0.5 Ab5:0.5 G5:0.5 | F5:0.5 G5:0.5 Ab5:0.5 | G5:0.5 Bb5:0.5 Ab5:0.5 | G5:1 B5:0.5 | F5:1 Ab5:0.5 | G5:0.5 Bb5:0.5 Ab5:0.5 |"
     "G5:1 B5:0.5 | F5:1 Ab5:0.5 | G5:0.5 Ab5:0.5 Bb5:0.5 | C6:0.5 C6:0.5 C6:0.5 | C6:0.5 C6:0.5 C6:0.5 | C6:0.5 Bb5:0.5 Ab5:0.5 | G5:0.5 Bb5:0.5 Ab5:0.5 |"
     "G5:0.5 F5:0.5 Eb5:0.5 | Eb5:0.5 D5:0.5 C5:0.5 | Bb4:0.5 Ab4:0.5 G4:0.5 | F4:1.5",
     "- | - | - | Fm | Fm | C7 | Fm | Fm | C7 | Fm | Fm | Fm | C7 | G7 | Fm | C7 | G7 | Fm | C7 | Fm | Fm | Fm | C7 | Fm | C7 | C7 | Fm",
     [("", 2, "block", 132)], transpose=-8, loops=2)

# ------------------------------------------------------------------ Clásica fácil
_SP1 = "E5:0.5 E5:0.5 E5:0.5 D5:0.25 C5:0.25 G5:1.5 G5:0.25 F5:0.25 | E5:0.5 E5:0.5 E5:0.5 D5:0.25 C5:0.25 G5:1.5 G5:0.25 F5:0.25"
_SP2 = "G5:0.5 F5:0.25 E5:0.25 F5:0.5 G5:0.5 A5:0.5 G5:1 C5:0.5 | G5:0.5 F5:0.25 E5:0.25 F5:0.5 G5:0.5 A5:0.5 G5:1 C5:0.5 | A5:0.5 G5:1 F5:0.5 E5:0.5 D5:0.25 C5:0.25 D5:1"
_add("La primavera de Vivaldi (tema)", "Antonio Vivaldi", CLASICA, (4, 4), "C",
     f"R:3.5 C5:0.5 | {_SP1} | E5:0.5 F5:0.25 G5:0.25 F5:0.5 E5:0.5 D5:0.5 B4:0.5 G4:0.5 C5:0.5 | {_SP1} |"
     f"E5:0.5 F5:0.25 G5:0.25 F5:0.5 E5:0.5 D5:1.5 C5:0.5 | {_SP2} | C5:3.5 C5:0.5 | {_SP2} | C5:4",
     "- | C | C | C G | C | C | C G | C | C | F G7 | C | C | C | F G7 | C", [(" (fácil)", 2, "bass", 76), ("", 3, "march", 96)])
_AU = "E5:0.5 E5:0.5 E5:0.5 F5:0.5 E5:1 E5:0.5 F5:0.5 | E5:0.5 E5:0.5 E5:0.5 F5:0.5 E5:1 E5:0.5 F5:0.5 | E5:0.5 D5:0.25 E5:0.25 F5:0.5 E5:0.5 D5:2"
_AUE = "E5:0.5 E5:0.5 E5:0.5 F5:0.5 E5:0.5 E5:0.5 E5:0.5 F5:0.5 | E5:0.5 D5:0.25 E5:0.25 F5:0.5 D5:0.5 C5:2"
_add("El otoño de Vivaldi (tema)", "Antonio Vivaldi", CLASICA, (4, 4), "C",
     f"{_AU} | {_AU.replace('5:', '4:')} | E5:0.5 E5:0.5 E5:0.5 G5:0.5 A4:1 A4:0.5 A4:0.5 | D5:0.5 D5:0.5 D5:0.5 F5:0.5 G4:1 G4:0.5 C5:0.5 |"
     f"{_AUE} | {_AUE.replace('5:', '4:')} | {_AUE}",
     "C | C | C G | C | C | C G | C Am | Dm G | C | G7 C | C | G7 C | C | G7 C", [(" (fácil)", 2, "bass", 80), ("", 3, "march", 104)])
_add("Canon de Pachelbel (arreglo)", "Johann Pachelbel", CLASICA, (4, 4), "C",
     "R:4 | R:4 | R:4 | R:4 | E5:2 D5:2 | C5:2 B4:2 | A4:2 G4:2 | A4:2 B4:2 | C5:2 B4:2 | A4:2 G4:2 | F4:2 E4:2 | F4:2 D4:2 |"
     "C5+E5:2 B4+D5:2 | A4+C5:2 G4+B4:2 | F4+A4:2 E4+G4:2 | F4+A4:2 G4+B4:2 |"
     "C5:0.5 E5:0.5 G5:0.5 E5:0.5 B4:0.5 D5:0.5 G5:0.5 D5:0.5 | A4:0.5 C5:0.5 E5:0.5 C5:0.5 G4:0.5 B4:0.5 E5:0.5 B4:0.5 |"
     "F4:0.5 A4:0.5 C5:0.5 A4:0.5 E4:0.5 G4:0.5 C5:0.5 G4:0.5 | F4:0.5 A4:0.5 C5:0.5 A4:0.5 G4:0.5 B4:0.5 D5:0.5 B4:0.5 | E4+C5:4",
     " | ".join(["C G | Am Em | F C | F G"] * 5) + " | C",
     [(" (fácil)", 2, "bass", 66), ("", 3, "arp", 72)])
_FE1 = "E5:0.5 D#5:0.5 E5:0.5 B4:0.5 D5:0.5 C5:0.5 | A4:1.5 C4:0.5 E4:0.5 A4:0.5 | B4:1.5 E4:0.5 G#4:0.5 B4:0.5"
_FE2 = "E5:0.5 D#5:0.5 E5:0.5 B4:0.5 D5:0.5 C5:0.5 | A4:1.5 C4:0.5 E4:0.5 A4:0.5 | B4:1.5 E4:0.5 C5:0.5 B4:0.5"
_FEL = "R:3 | A2:0.5 E3:0.5 A3:0.5 R:1.5 | E2:0.5 E3:0.5 G#3:0.5 R:1.5 | A2:0.5 E3:0.5 A3:0.5 R:1.5"
_add("Para Elisa (tema fácil)", "Ludwig van Beethoven", CLASICA, (3, 4), "Am",
     f"R:2 E5:0.5 D#5:0.5 | {_FE1} | C5:1.5 E4:0.5 E5:0.5 D#5:0.5 | {_FE2} | A4:1.5 B4:0.5 C5:0.5 D5:0.5 |"
     "E5:1.5 G4:0.5 F5:0.5 E5:0.5 | D5:1.5 F4:0.5 E5:0.5 D5:0.5 | C5:1.5 E4:0.5 D5:0.5 C5:0.5 | B4:2 E5:0.5 D#5:0.5 |"
     f"{_FE1} | C5:1.5 E4:0.5 E5:0.5 D#5:0.5 | {_FE2} | A4:3", "", [("", 2, None, 100)],
     left=f"R:3 | {_FEL} | {_FEL} | C3:0.5 G3:0.5 C4:0.5 R:1.5 | G2:0.5 G3:0.5 B3:0.5 R:1.5 | A2:0.5 E3:0.5 A3:0.5 R:1.5 | E2:0.5 E3:0.5 R:2 | {_FEL} | {_FEL}")
_MO = "G5:0.5 E5:0.5 D5:0.5 C5:0.5 D5:0.5 E5:0.5 | G5:0.5 E5:0.5 D5:0.5 C5:0.5 D5:0.25 E5:0.25 D5:0.25 E5:0.25 | G5:0.5 E5:0.5 G5:0.5 A5:0.5 E5:0.5 A5:0.5 | G5:0.5 E5:0.5 D5:0.5 C5:1.5"
_add("La mañana de Peer Gynt (tema)", "Edvard Grieg", CLASICA, (3, 4), "C",
     f"{_MO} | {_MO.replace('5:', '4:')} | {_MO} | C5:3", "C | C | C Am | C | C | C | C Am | C | C | C | C Am | C | C", [("", 2, "bass", 72)])
_HA1 = "D5:0.5 C#5:0.5 | C5:1 B4:0.5 Bb4:0.5"
_add("Habanera de Carmen (tema)", "Georges Bizet", CLASICA, (2, 4), "Dm",
     f"R:1 {_HA1} | A4:1 G#4:0.5 G4:0.5 | F4:1 G4:0.5 F4:0.5 | E4:1 {_HA1} | A4:1 G4:0.5 F4:0.5 | E4:1 F4:0.5 E4:0.5 | D4:1 {_HA1} |"
     f"A4:1 G#4:0.5 G4:0.5 | F4:1 G4:0.5 F4:0.5 | E4:1 {_HA1} | A4:1 G4:0.5 F4:0.5 | E4:1 F4:0.5 E4:0.5 | D4:2", "",
     [("", 2, None, 66)],
     left=" | ".join(["D3:0.75 A3:0.25 F3:0.5 A3:0.5"] * 4 + ["C#3:0.75 A3:0.25 E3:0.5 A3:0.5"] * 4 + ["D3:0.75 A3:0.25 F3:0.5 A3:0.5"] * 4
                     + ["C#3:0.75 A3:0.25 E3:0.5 A3:0.5"] * 4 + ["D3+A3:2"]))

# ------------------------------------------------------------------ Tradicional
_add("When the Saints Go Marching In", "Tradicional estadounidense", INFANTIL, (4, 4), "C",
     "R:1 C4:1 E4:1 F4:1 | G4:4 | R:1 C4:1 E4:1 F4:1 | G4:4 | R:1 C4:1 E4:1 F4:1 | G4:2 E4:2 | C4:2 E4:2 | D4:4 |"
     "R:1 E4:1 E4:1 D4:1 | C4:3 C4:1 | E4:2 G4:1 G4:1 | F4:4 | R:1 E4:1 F4:1 G4:1 | E4:2 C4:2 | D4:4 | C4:4",
     "- | C | C | C | C | C | C | G7 | G7 | C | C | F | F | C | G7 | C", _two(120, 160))
_AGA = "G4:2 B4:0.5 G4:0.5 | B4:2 A4:1 | G4:2 E4:1 | D4:2 D4:1 | G4:2 B4:0.5 G4:0.5 | B4:2 A4:1"
_add("Amazing Grace", "Tradicional", INFANTIL, (3, 4), "G",
     f"R:2 D4:1 | {_AGA} | D5:3 | R:2 B4:1 | D5:2 B4:0.5 G4:0.5 | B4:2 A4:1 | G4:2 E4:1 | D4:2 D4:1 | G4:2 B4:0.5 G4:0.5 | B4:2 A4:1 | G4:3",
     "- | G | G | C | G | G | G | D | D | G | G | C | G | G | D7 | G", [(" (fácil)", 1, "bass", 76), ("", 3, "arp", 84)])
