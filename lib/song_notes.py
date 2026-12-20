"""Extract MIDI notes with the same channel remap and timing as ``LearnMIDI.load_midi``.

Deliberately does not import ``learnmidi`` (no threads, no LEDs). The ``i`` of each
note is its index among the non-meta messages, i.e. ``LearnMIDI.notes_time`` /
``current_idx``.
"""
import mido

_MIN_DURATION = 0.05  # seconds, for notes whose off arrives with the on (or never)


def extract_notes(midi_path: str) -> dict:
    mid = mido.MidiFile(midi_path, clip=True)  # same clip=True as the engine

    tempo_us = None
    time_signature = [4, 4]
    key_sig = None
    seen_ts = seen_key = False
    for track in mid.tracks:
        for msg in track:
            if msg.type == 'time_signature' and not seen_ts:
                time_signature = [msg.numerator, msg.denominator]
                seen_ts = True
            elif msg.type == 'key_signature' and not seen_key:
                key_sig = msg.key
                seen_key = True

    # Channel remap as in load_midi: track k -> channel k + offset (offset 1 iff 2 tracks).
    two_hands = len(mid.tracks) == 2
    offset = 1 if two_hands else 0
    for k, track in enumerate(mid.tracks):
        for msg in track:
            if not msg.is_meta and msg.type in ('note_on', 'note_off'):
                msg.channel = k + offset
                if msg.type == 'note_off':
                    msg.velocity = 0

    notes = []
    open_notes = {}  # (channel, note) -> [notes awaiting their off, oldest first]
    idx = 0
    time_passed = 0
    # Iterate only after the remap: mido hands back stale channels if ``mid`` was
    # iterated before the tracks were edited, so the tempo is read in this same pass.
    for msg in mid:  # same iteration as load_midi's notes_time
        if msg.is_meta:
            if msg.type == 'set_tempo' and tempo_us is None:
                tempo_us = msg.tempo  # first set_tempo, like learnmidi.get_tempo
            continue
        time_passed += msg.time
        if msg.type == 'note_on' and msg.velocity > 0:
            hand = None
            if two_hands:
                hand = {1: "R", 2: "L"}.get(msg.channel)
            note = {"t": time_passed, "d": None, "n": msg.note, "h": hand, "i": idx}
            notes.append(note)
            open_notes.setdefault((msg.channel, msg.note), []).append(note)
        elif msg.type in ('note_on', 'note_off'):  # note_on with velocity 0 is an off
            pending = open_notes.get((msg.channel, msg.note))
            if pending:
                note = pending.pop(0)
                note["d"] = max(time_passed - note["t"], _MIN_DURATION)
        idx += 1

    duration = time_passed
    for note in notes:
        if note["d"] is None:
            note["d"] = max(duration - note["t"], _MIN_DURATION)
    notes.sort(key=lambda x: (x["t"], x["n"]))
    return {
        "tempo_us": 500000 if tempo_us is None else tempo_us,
        "ticks_per_beat": mid.ticks_per_beat,
        "time_signature": time_signature,
        "key_sig": key_sig,
        "duration": duration,
        "notes": notes,
    }
