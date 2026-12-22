"""Listening to a song from the list: the piano plays it, with no lights and no learning engine.

One song at a time. It ends by itself, on stop(), or when the practice screen starts playing."""
import threading

import mido

from lib import song_volume
from lib.log_setup import logger

_lock = threading.Lock()
_current = None                # the _Player that was started last


def _load(path):
    """[(seconds to wait, message)] without the silence at the start; channels as in LearnMIDI."""
    mid = mido.MidiFile(path, clip=True)
    offset = 1 if len(mid.tracks) == 2 else 0
    for k, track in enumerate(mid.tracks):
        for msg in track:
            if msg.type in ("note_on", "note_off", "control_change"):
                msg.channel = min(15, k + offset)
    out, wait, started = [], 0.0, False
    for msg in mid:
        wait += msg.time
        if msg.type not in ("note_on", "note_off") and not (msg.type == "control_change" and msg.control == 64):
            continue
        out.append((wait if started else 0.0, msg))
        started = started or (msg.type == "note_on" and msg.velocity > 0)
        wait = 0.0
    return out


class _Player(threading.Thread):
    def __init__(self, name, steps, ports, volume, interrupted):
        super().__init__(daemon=True, name="song-preview")
        self.song, self.steps, self.ports = name, steps, ports
        self.volume, self.interrupted = volume, interrupted
        self.level = song_volume.level_of([m for _, m in steps])
        self.ended = threading.Event()

    def _send(self, msg):
        port = self.ports.playport     # read each time: the piano may be plugged in again
        if port is not None:
            port.send(msg)

    def run(self):
        sounding, channels = set(), set()
        try:
            for wait, msg in self.steps:
                while wait > 0 and not self.ended.is_set() and not self.interrupted():
                    self.ended.wait(min(wait, 0.1))
                    wait -= 0.1
                if self.ended.is_set() or self.interrupted():
                    break
                channels.add(msg.channel)
                if msg.type != "control_change":
                    key = (msg.channel, msg.note)
                    sounding.add(key) if msg.type == "note_on" and msg.velocity else sounding.discard(key)
                self._send(song_volume.at_volume(msg, self.level, self.volume()))
        except Exception as e:         # the piano was unplugged
            logger.warning("song preview: %s", e)
        finally:
            self.ended.set()
            try:
                for channel, note in sounding:
                    self._send(mido.Message("note_off", channel=channel, note=note, velocity=0))
                for channel in channels:
                    self._send(mido.Message("control_change", channel=channel, control=64, value=0))
            except Exception as e:
                logger.warning("song preview: %s", e)


def _stop():
    global _current
    if _current is not None:
        _current.ended.set()
        _current.join(2)
        _current = None


def stop():
    with _lock:
        _stop()


def play(path, name, ports, volume, interrupted):
    """Start a song and return its length in seconds. volume() is asked at every note;
    interrupted() ends it. Raises when the file cannot be read."""
    global _current
    steps = _load(path)
    with _lock:
        _stop()
        _current = _Player(name, steps, ports, volume, interrupted)
        _current.start()
    return sum(wait for wait, _ in steps)


def playing():
    """The file name of the song that is sounding, or None."""
    player = _current
    return player.song if player is not None and not player.ended.is_set() else None
