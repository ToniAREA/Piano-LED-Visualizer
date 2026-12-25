"""Listening to a song from the list: the piano plays it, with no lights and no learning engine.

One song at a time. It ends by itself, on stop(), or when the practice screen starts playing."""
import threading
import time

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
        self.seconds = sum(wait for wait, _ in steps)
        self.position = 0.0
        self.finished = False          # it came to its end by itself
        self._paused = False

    def pause(self, on):
        self._paused = on

    def _over(self):
        return self.ended.is_set() or self.interrupted()

    def _wait_until(self, due):
        """Wait for a moment, and as long as it is paused; returns the moment, moved by the pause."""
        while not self._over():
            if self._paused:
                since = time.monotonic()
                self._silence()
                while self._paused and not self._over():
                    self.ended.wait(0.05)
                due += time.monotonic() - since
            left = due - time.monotonic()
            if left <= 0:
                break
            self.ended.wait(min(left, 0.1))
        return due

    def _silence(self):
        for channel, note in self.sounding:
            self._send(mido.Message("note_off", channel=channel, note=note, velocity=0))
        self.sounding.clear()
        for channel in self.channels:
            self._send(mido.Message("control_change", channel=channel, control=64, value=0))

    def _send(self, msg):
        port = self.ports.playport     # read each time: the piano may be plugged in again
        if port is not None and msg is not None:
            port.send(msg)

    def run(self):
        self.sounding, self.channels = sounding, channels = set(), set()
        due = time.monotonic()
        try:
            for wait, msg in self.steps:
                due = self._wait_until(due + wait)
                if self._over():
                    break
                self.position += wait
                channels.add(msg.channel)
                if msg.type != "control_change":
                    key = (msg.channel, msg.note)
                    sounding.add(key) if msg.type == "note_on" and msg.velocity else sounding.discard(key)
                self._send(song_volume.at_volume(msg, self.level, self.volume()))
            else:
                self.finished = True
        except Exception as e:         # the piano was unplugged
            logger.warning("song preview: %s", e)
        finally:
            self.ended.set()
            try:
                self._silence()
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
    """Start a song and return its player (seconds, position, pause(), finished). volume() is asked at every note;
    interrupted() ends it. Raises when the file cannot be read."""
    global _current
    steps = _load(path)
    with _lock:
        _stop()
        _current = _Player(name, steps, ports, volume, interrupted)
        _current.start()
        return _current


def playing():
    """The file name of the song that is sounding, or None."""
    player = _current
    return player.song if player is not None and not player.ended.is_set() else None
