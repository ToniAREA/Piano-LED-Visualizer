"""Extract MIDI notes with the same channel remap and timing as ``LearnMIDI.load_midi``.

Deliberately does not import ``learnmidi`` (no threads, no LEDs). The ``i`` of each
note is its index among the non-meta messages, i.e. ``LearnMIDI.notes_time`` /
``current_idx``.
"""
import mido

_MIN_DURATION = 0.05  # seconds, for notes whose off arrives with the on (or never)


def _bar_times(mid) -> list:
    """Start (seconds, in the notes' time base) of every measure.

    Measures are laid out in ticks from every time_signature (4/4 until the first one);
    a signature change starts a new measure, so a short first measure (a pickup) counts
    as its own. Ticks go to seconds with every set_tempo, as mido's iteration does. The
    notes' ``t`` skips the delta times of meta messages (like the engine), so each bar
    keeps the offset between real time and that base at the last message before it.
    """
    tpb = mid.ticks_per_beat
    tempo = 500000
    tick = 0
    real = base = 0.0
    signatures = []  # (tick, numerator, denominator)
    points = []      # (tick, real seconds, real - base, tempo after this message)
    for msg in mido.merge_tracks(mid.tracks):
        delta = mido.tick2second(msg.time, tpb, tempo) if msg.time > 0 else 0.0
        tick += msg.time
        real += delta
        if not msg.is_meta:
            base += delta
        if msg.type == 'time_signature':
            signatures.append((tick, msg.numerator, msg.denominator))
        elif msg.type == 'set_tempo':
            tempo = msg.tempo
        points.append((tick, real, real - base, tempo))
    end_tick = tick

    starts = []
    pos, num, den, k = 0, 4, 4, 0
    while True:
        while k < len(signatures) and signatures[k][0] <= pos:
            _, num, den = signatures[k]
            k += 1
        if pos >= end_tick and starts:
            break
        starts.append(pos)
        nxt = pos + max(1, round(num * tpb * 4 / den))
        if k < len(signatures) and pos < signatures[k][0] < nxt:
            nxt = signatures[k][0]
        pos = nxt

    bars, j = [], 0
    p_tick, p_real, p_drift, p_tempo = 0, 0.0, 0.0, 500000
    for start in starts:
        while j < len(points) and points[j][0] <= start:
            p_tick, p_real, p_drift, p_tempo = points[j]
            j += 1
        seconds = p_real + mido.tick2second(start - p_tick, tpb, p_tempo)
        bars.append(max(0.0, seconds - p_drift))
    return bars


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
    offset = 1 if len(mid.tracks) == 2 else 0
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
            hand = {1: "R", 2: "L"}.get(msg.channel)  # remapped channel, as the LEDs
            note = {"t": time_passed, "d": None, "n": msg.note, "h": hand, "i": idx, "v": msg.velocity}
            notes.append(note)
            open_notes.setdefault((msg.channel, msg.note), []).append(note)
        elif msg.type in ('note_on', 'note_off'):  # note_on with velocity 0 is an off
            pending = open_notes.get((msg.channel, msg.note))
            if pending:
                note = pending.pop(0)
                note["d"] = max(time_passed - note["t"], _MIN_DURATION)
        idx += 1

    duration = time_passed
    bars = _bar_times(mid)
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
        "bars": bars,
        "notes": notes,
    }
