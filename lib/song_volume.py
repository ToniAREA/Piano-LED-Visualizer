"""How loud the songs sound on the piano.

A piano has no volume in a MIDI file: each note says how hard its key is struck (velocity,
1 to 127), and most files strike much harder than somebody who is practising. Every song is
brought to the chosen volume by its typical note, so its soft and loud parts are kept.
"""
from statistics import median

DEFAULT, LOWEST, HIGHEST, STEP = 40, 10, 100, 10
SOFTEST = 8                    # below this most pianos do not sound
CHANNEL_VOLUME = (7, 11)       # controllers a file could use to change the piano's own volume


def valid(value):
    """The volume as a multiple of STEP in range; DEFAULT when it is missing or senseless."""
    try:
        value = int(value)
    except (TypeError, ValueError):
        return DEFAULT
    return min(HIGHEST, round(value / STEP) * STEP) if value >= LOWEST else DEFAULT


def level_of(tracks):
    """The typical velocity of a song's notes."""
    notes = [m.velocity for m in tracks if m.type == "note_on" and m.velocity > 0]
    return median(notes) if notes else 64


def at_volume(msg, level, volume):
    """The message to send to the piano (a changed copy), or None for one to leave out."""
    if msg.type == "control_change" and msg.control in CHANNEL_VOLUME:
        return None
    if msg.type != "note_on" or msg.velocity == 0:
        return msg
    return msg.copy(velocity=max(SOFTEST, min(127, round(msg.velocity * 1.27 * volume / level))))
