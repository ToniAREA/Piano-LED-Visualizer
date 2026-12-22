"""Places in a loaded song, for moving through it and marking a section while it plays.

A "cut" is an index into LearnMIDI.song_tracks (meta messages included), which is what the
engine and its start/end percentages use. notes_time has the time of each non-meta message."""
from bisect import bisect_left, bisect_right

EPS = 0.02  # seconds: messages this close belong together


def nonmeta_before(tracks, cut):
    return sum(1 for msg in tracks[:max(0, cut)] if not msg.is_meta)


def cut_of(tracks, note_idx):
    """The cut of the note_idx-th non-meta message (len(tracks) past the last one)."""
    seen = 0
    for cut, msg in enumerate(tracks):
        if not msg.is_meta:
            if seen == note_idx:
                return cut
            seen += 1
    return len(tracks)


def seek_place(tracks, times, pos):
    """(cut, wait): where to play from to be at pos seconds, and the time to its next message."""
    k = bisect_left(times, pos - EPS)
    k = min(k, max(0, len(times) - 1))
    return cut_of(tracks, k), max(0.0, times[k] - pos) if times else 0.0


def _onset_before(tracks, times, pos):
    """Time of the last note that starts at or before pos (the first note if none does)."""
    found = first = None
    k = 0
    for msg in tracks:
        if msg.is_meta:
            continue
        if k >= len(times):
            break
        if msg.type == "note_on" and msg.velocity > 0:
            first = times[k] if first is None else first
            if times[k] <= pos + EPS:
                found = times[k]
        k += 1
    return found if found is not None else (first or 0.0)


def start_cut(tracks, times, pos):
    """A section that starts with the note at pos; 0 when that is the first note."""
    onset = _onset_before(tracks, times, pos)
    first = _onset_before(tracks, times, -1)
    return 0 if onset <= first else cut_of(tracks, bisect_left(times, onset - 1e-6))


def end_cut(tracks, times, pos):
    """A section that ends with the note at pos. It includes the next message too: the engine
    waits for the notes on the line when it reaches the one after them."""
    onset = _onset_before(tracks, times, pos)
    return min(len(tracks), cut_of(tracks, bisect_right(times, onset + EPS)) + 1)


def percent_of(tracks, cut):
    """The percentage that int(percent * len / 100) turns back into this cut."""
    if cut <= 0 or not tracks:
        return 0
    return 100 if cut >= len(tracks) else round((cut + 0.5) * 100 / len(tracks), 6)
