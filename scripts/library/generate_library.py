"""Write the varied song library: carols, mystery, Vivaldi, classics and ragtime.

    .venv/bin/python -m scripts.library.generate_library [--out DIR] [--cache DIR]

Two sources, both free of rights problems: our own arrangements of public-domain melodies
(``arrangements.py``) and Mutopia Project scores (``mutopia.py``), downloaded once to the cache.
Every file is rewritten as in ``scripts/course``: 3 tracks (meta, «Derecha», «Izquierda»), piano
only, so the app knows which hand plays each note. The output, ``_midi_library/extra/``, is
git-excluded; ``scripts/build_songs.py`` adds it to the deployable ``Songs`` folder.
"""
import argparse
import io
import json
import os
import re
import sys
import urllib.request
import zipfile

import mido

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from scripts.library.arrangements import ARRANGEMENTS
from scripts.library.arranger import accompany, melody
from scripts.library.mutopia import PIECES

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_OUT = os.path.join(ROOT, "_midi_library", "extra")
EXTRA_FILE = "extra.json"
TICKS = 480
VELOCITY = 80


# ---------------------------------------------------------------- notes: [start, end, pitch, velocity]
def clean(notes):
    """One hand: no doubled notes and no overlap of a key with itself."""
    out = {}
    for start, end, pitch, velocity in sorted(notes):
        line = out.setdefault(pitch, [])
        if line and line[-1][0] == start:
            line[-1][1] = max(line[-1][1], end)
            continue
        if line and line[-1][1] > start:
            line[-1][1] = start
        line.append([start, end, pitch, velocity])
    return sorted(n for line in out.values() for n in line if n[1] > n[0])


def read_tracks(mid):
    tracks, meta = [], []
    for track in mid.tracks:
        now, held, notes = 0, {}, []
        for msg in track:
            now += msg.time
            if msg.type in ("set_tempo", "time_signature", "key_signature"):
                meta.append((now, msg))
            elif msg.type == "note_on" and msg.velocity:
                held.setdefault((msg.channel, msg.note), []).append((now, msg.velocity))
            elif msg.type in ("note_on", "note_off") and held.get((msg.channel, msg.note)):
                start, velocity = held[(msg.channel, msg.note)].pop(0)
                notes.append([start, now, msg.note, velocity])
        if notes:
            tracks.append((track.name, notes))
    return tracks, sorted(meta, key=lambda m: m[0])


def write_midi(path, title, hands, meta, ticks_per_beat):
    mid = mido.MidiFile(type=1, ticks_per_beat=ticks_per_beat)
    head = mido.MidiTrack([mido.MetaMessage("track_name", name=title.encode("latin-1", "replace").decode("latin-1"), time=0)])
    now = 0
    for at, msg in meta:
        head.append(msg.copy(time=at - now))
        now = at
    head.append(mido.MetaMessage("end_of_track", time=0))
    mid.tracks.append(head)
    for channel, (name, notes) in enumerate(zip(("Derecha", "Izquierda"), hands)):
        track = mido.MidiTrack([mido.MetaMessage("track_name", name=name, time=0),
                                mido.Message("program_change", channel=channel, program=0, time=0)])
        events = []
        for start, end, pitch, velocity in notes:
            events += [(start, 1, pitch, velocity), (end, 0, pitch, 0)]
        now = 0
        for at, on, pitch, velocity in sorted(events):
            track.append(mido.Message("note_on" if on else "note_off", channel=channel, note=pitch,
                                      velocity=velocity, time=at - now))
            now = at
        track.append(mido.MetaMessage("end_of_track", time=0))
        mid.tracks.append(track)
    mid.save(path)


def single_tempo(hands, meta, ticks_per_beat):
    """Move the tempo changes into the notes when they matter.

    ``lib/learnmidi.py`` plays the whole song at its first tempo, so a slow introduction would
    drag the rest. Beyond 10 % the notes are re-timed to the tempo that rules the longest.
    """
    tempos = [(at, m.tempo) for at, m in meta if m.type == "set_tempo"]
    if not tempos or tempos[0][0] > 0:
        tempos.insert(0, (0, 500000))
    end = max(n[1] for notes in hands for n in notes)
    spans = [(at, min(following, end), tempo) for (at, tempo), following
             in zip(tempos, [at for at, _ in tempos[1:]] + [end]) if at < end]
    real = sum((b - a) * tempo for a, b, tempo in spans)
    if abs(end * tempos[0][1] / real - 1) <= 0.1:
        return hands, meta
    ruling = {}
    for a, b, tempo in spans:
        ruling[tempo] = ruling.get(tempo, 0) + (b - a) * tempo
    base = max(ruling, key=ruling.get)

    def move(tick):
        return round(sum((min(b, tick) - a) * tempo for a, b, tempo in spans if a < tick) / base)

    moved = [[[move(a), max(move(b), move(a) + 1), p, v] for a, b, p, v in notes] for notes in hands]
    rest = [(move(at), m) for at, m in meta if m.type != "set_tempo"]
    return moved, [(0, mido.MetaMessage("set_tempo", tempo=base, time=0))] + rest


# ---------------------------------------------------------------- piano reductions
def _mean(notes):
    return sum(n[2] for n in notes) / len(notes)


def two_hands(tracks):
    parts = sorted((notes for _, notes in tracks), key=_mean, reverse=True)
    if len(parts) <= 2:
        return (parts + [[]])[:2]
    if len(parts) == 4:  # two staves per hand, in score order
        return tracks[0][1] + tracks[1][1], tracks[2][1] + tracks[3][1]
    middle = (_mean(parts[0]) + _mean(parts[-1])) / 2
    right = [n for p in parts if _mean(p) >= middle for n in p]
    return right, [n for p in parts if _mean(p) < middle for n in p]


def thin(notes, beat):
    """String tremolo -> playable: a key repeated faster than an eighth is held instead."""
    out = []
    for note in sorted(notes):
        if out and out[-1][2] == note[2] and note[0] - out[-1][0] < beat / 2 and note[0] - out[-1][1] <= beat / 16:
            out[-1][1] = max(out[-1][1], note[1])
        else:
            out.append(list(note))
    return out


def top_line(lines):
    """The leading voice: the first line that is playing, else the next ones."""
    out = []
    for line in lines:
        busy = sorted((n[0], n[1]) for n in out)
        for note in line:
            if not any(a < note[1] and b > note[0] for a, b in busy):
                out.append(list(note))
    return sorted(out)


def top_voices(notes, voices):
    """Up to ``voices`` notes sounding together, the highest ones, within an octave."""
    out = []
    starts = {}
    for note in notes:
        starts.setdefault(note[0], []).append(note)
    for start in sorted(starts):
        sounding = [n[2] for n in notes if n[0] < start < n[1]]
        group = sorted(starts[start], key=lambda n: -n[2])
        top = max([group[0][2]] + sounding)
        keep = [n for n in group if top - n[2] <= 12 and sum(p > n[2] for p in sounding) < voices]
        out += [list(n) for n in keep[:voices]]
    return out


def reduce_strings(mode, tracks, beat):
    part = {name.strip(":").lower(): notes for name, notes in tracks}
    if mode == "spring2":
        return thin(part["solo"], beat), [[a, b, p - 12, v] for a, b, p, v in thin(part["violintwo"], beat)]
    if mode == "canon":
        violins = part["violini"] + part["violinii"] + part["violiniii"]
        return top_voices(violins, 2), part["violoncello"]
    right = top_line([thin(part["solo"], beat), thin(part["violinone"], beat)])
    return top_voices(right, 2), thin(part["cello"], beat)


# ---------------------------------------------------------------- sources
def fetch(piece_id, url, member, cache):
    path = os.path.join(cache, f"{piece_id}.{url.rsplit('.', 1)[-1]}")
    if not os.path.exists(path):
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(request, timeout=30).read()
        with open(path, "wb") as f:
            f.write(data)
    if member is None:
        return mido.MidiFile(path, clip=True)
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if os.path.basename(n) == member)
        return mido.MidiFile(file=io.BytesIO(z.read(name)), clip=True)


def file_name(title, composer=None):
    surname = (composer or "").replace(" hijo", "").split()[-1:]
    text = " - ".join(surname + [title.replace("–", "-")])
    return re.sub(r'[\\/:*?"<>|«»]', "", text).replace("  ", " ").strip() + ".mid"


def _entry(name, title, composer, genre, level, path, source, license_, hands=2):
    return {"file": name, "title": title, "composer": composer, "genre": genre, "level": level,
            "hands": hands, "duration": max(1, round(mido.MidiFile(path).length)),
            "section": "repertorio", "lesson": None, "source": source, "license": license_}


def write_piece(piece, out, cache):
    piece_id, url, member, title, composer, level, genre, seconds, mode, license_ = piece
    mid = fetch(piece_id, url, member, cache)
    tracks, meta = read_tracks(mid)
    beat = mid.ticks_per_beat
    right, left = reduce_strings(mode, tracks, beat) if mode else two_hands(tracks)
    if seconds:
        factor = seconds / mid.length
        if not any(m.type == "set_tempo" and at == 0 for at, m in meta):
            meta.insert(0, (0, mido.MetaMessage("set_tempo", tempo=500000, time=0)))
        meta = [(at, m.copy(tempo=min(16777215, round(m.tempo * factor))) if m.type == "set_tempo" else m) for at, m in meta]
    name = file_name(title, composer)
    path = os.path.join(out, name)
    hands, meta = single_tempo((clean(right), clean(left)), meta, beat)
    write_midi(path, title, hands, meta, beat)
    adapted = ", reducción propia" if mode else ""
    return _entry(name, title, composer, genre, level, path,
                  f"Mutopia Project n.º {piece_id}{adapted}", license_)


def _notes(part, loops):
    out, now = [], 0
    for _ in range(loops):
        for pitch, beats in part:
            length = round(beats * TICKS)
            for p in () if pitch is None else pitch if isinstance(pitch, tuple) else (pitch,):
                out.append([now, now + length, p, VELOCITY])
            now += length
    return out


def write_arrangement(item, version, out):
    suffix, level, style, tempo = version
    meter = item["meter"]
    right = melody(item["melody"], meter, item["transpose"])
    left = (melody(item["left"], meter) if item["left"]
            else accompany(item["chords"], right, meter, style, item["transpose"]))
    if abs(sum(b for _, b in right) - sum(b for _, b in left)) > 1e-9:
        raise ValueError(f"{item['title']}: the hands differ in length")
    title = item["title"] + suffix
    meta = [(0, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(tempo))),
            (0, mido.MetaMessage("time_signature", numerator=meter[0], denominator=meter[1])),
            (0, mido.MetaMessage("key_signature", key=item["key"]))]
    name = file_name(title)
    path = os.path.join(out, name)
    write_midi(path, title, (clean(_notes(right, item["loops"])), clean(_notes(left, item["loops"]))), meta, TICKS)
    return _entry(name, title, item["composer"], item["genre"], level, path,
                  "Arreglo propio", "Melodía de dominio público")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Genera la biblioteca variada de canciones.")
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--cache", help="descargas de Mutopia (por defecto OUT/descargas)")
    parser.add_argument("--only-own", action="store_true", help="solo los arreglos propios, sin internet")
    args = parser.parse_args(argv)
    cache = args.cache or os.path.join(args.out, "descargas")
    os.makedirs(cache, exist_ok=True)
    entries = [write_arrangement(item, version, args.out)
               for item in ARRANGEMENTS for version in item["versions"]]
    if not args.only_own:
        entries += [write_piece(piece, args.out, cache) for piece in PIECES]
    with open(os.path.join(args.out, EXTRA_FILE), "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(entries)} canciones escritas en {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
