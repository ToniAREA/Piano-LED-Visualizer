"""Write the beginner course as MIDI files plus ``course.json`` (catalog entries).

    .venv/bin/python -m scripts.course.generate_course [--out DIR]

Each lesson is a type-1 MIDI file with exactly 3 tracks (meta, «Derecha», «Izquierda»),
480 ticks per beat and acoustic piano only, so ``lib/learnmidi.py`` maps the right hand
to channel 1 and the left hand to channel 2. The default output folder,
``_midi_library/course/``, is git-excluded: generated files are never committed.
"""
import argparse
import json
import os
import sys

import mido

# Run as a file the repo root is not on sys.path: add it.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from scripts.course.lessons import LESSONS

TICKS_PER_BEAT = 480
VELOCITY = 80
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_OUT = os.path.join(ROOT, "_midi_library", "course")

CATALOG_DEFAULTS = {
    "genre": "Tradicional e infantil",
    "composer": "Curso Piano LED",
    "section": "curso",
    "source": "Generado",
    "license": "Uso doméstico",
}


def lesson_title(lesson):
    return f"Lección {lesson['n']} · {lesson['title']}"


def lesson_file_name(lesson):
    return f"Lección {lesson['n']:02d} - {lesson['title']}.mid"


def lesson_beats(lesson):
    return sum(beats for _, beats in lesson["right"])


def lesson_seconds(lesson):
    return lesson_beats(lesson) * 60 / lesson["tempo"]


def _hand_track(name, part, channel):
    """A track with the notes of one hand: offs sort before ons on the same tick."""
    track = mido.MidiTrack([mido.MetaMessage("track_name", name=name, time=0)])
    if not part:
        track.append(mido.MetaMessage("end_of_track", time=0))
        return track
    track.append(mido.Message("program_change", channel=channel, program=0, time=0))
    events = []  # (tick, 0 = off / 1 = on, pitch)
    tick = 0
    for pitch, beats in part:
        length = round(beats * TICKS_PER_BEAT)
        if pitch is not None:
            for p in pitch if isinstance(pitch, tuple) else (pitch,):
                events.append((tick, 1, p))
                events.append((tick + length, 0, p))
        tick += length
    events.sort()
    now = 0
    for at, on, pitch in events:
        kind = "note_on" if on else "note_off"
        track.append(mido.Message(kind, channel=channel, note=pitch,
                                  velocity=VELOCITY if on else 0, time=at - now))
        now = at
    track.append(mido.MetaMessage("end_of_track", time=tick - now))
    return track


def write_lesson(lesson, path):
    """Write one lesson as a 3-track type-1 MIDI file at ``path``."""
    numerator, denominator = lesson["meter"]
    meta = mido.MidiTrack([
        mido.MetaMessage("track_name", name=lesson_title(lesson), time=0),
        mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(lesson["tempo"]), time=0),
        mido.MetaMessage("time_signature", numerator=numerator, denominator=denominator,
                         time=0),
        mido.MetaMessage("key_signature", key=lesson["key"], time=0),
        mido.MetaMessage("end_of_track", time=0),
    ])
    mid = mido.MidiFile(type=1, ticks_per_beat=TICKS_PER_BEAT)
    mid.tracks.append(meta)
    mid.tracks.append(_hand_track("Derecha", lesson["right"], 0))
    mid.tracks.append(_hand_track("Izquierda", lesson["left"], 1))
    mid.save(path)


def catalog_entry(lesson):
    return {
        "file": lesson_file_name(lesson),
        "title": lesson_title(lesson),
        "composer": CATALOG_DEFAULTS["composer"],
        "genre": CATALOG_DEFAULTS["genre"],
        "level": lesson["level"],
        "hands": lesson["hands"],
        "duration": round(lesson_seconds(lesson)),
        "section": CATALOG_DEFAULTS["section"],
        "lesson": lesson["n"],
        "source": CATALOG_DEFAULTS["source"],
        "license": CATALOG_DEFAULTS["license"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Genera las lecciones del curso de piano.")
    parser.add_argument("--out", default=DEFAULT_OUT,
                        help="carpeta de salida (por defecto _midi_library/course)")
    args = parser.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    entries = []
    for lesson in LESSONS:
        write_lesson(lesson, os.path.join(args.out, lesson_file_name(lesson)))
        entries.append(catalog_entry(lesson))
    with open(os.path.join(args.out, "course.json"), "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(entries)} lecciones escritas en {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
