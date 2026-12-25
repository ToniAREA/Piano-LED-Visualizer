"""The piano as a music player: a queue of songs that play one after another (lib/song_preview.py
plays each of them), in order or shuffled, once or round and round.

It goes on when its page is closed. It ends on stop(), at the end of the queue, or when somebody
starts practising."""
import random
import threading

from lib import song_preview
from lib.log_setup import logger

GAP = 1.5                      # seconds of silence between songs
RESTART = 3                    # «previous» after this many seconds goes to the start of the song


class Jukebox:
    def __init__(self):
        self._lock = threading.RLock()
        self._run = None       # the _Run that was started last

    def start(self, songs, open_song, shuffle=False, repeat=True, source=None, first=None):
        """songs: file names; open_song(name) starts one and returns its player, or raises."""
        self.stop()
        with self._lock:
            self._run = _Run(list(songs), open_song, shuffle, repeat, source, first)
            self._run.start()

    def stop(self):
        with self._lock:
            run, self._run = self._run, None
        if run is not None:
            run.end()

    def state(self):
        run = self._run
        return run.state() if run is not None and run.is_alive() else None

    def command(self, action, value=None):
        """"pause", "resume", "next", "prev", "shuffle" or "repeat" (value: bool). False: not playing."""
        run = self._run
        if run is None or not run.is_alive():
            return False
        run.command(action, value)
        return True


class _Run(threading.Thread):
    def __init__(self, songs, open_song, shuffle, repeat, source, first):
        super().__init__(daemon=True, name="jukebox")
        self.songs, self.open_song, self.repeat, self.source = songs, open_song, repeat, source
        self.lock = threading.RLock()
        self.wake = threading.Event()  # something to look at before the gap is over
        self.over = False
        self.target = None             # the place in the queue that a button asked for
        self.player = None
        self.paused = False
        self.at = songs.index(first) if first in songs else 0
        self.order, self.shuffled = list(songs), False
        if shuffle:
            self._shuffle(True, keep=first in songs)

    def _shuffle(self, on, keep=True):
        now = self.order[self.at]
        self.shuffled = on
        if not on:
            self.order, self.at = list(self.songs), self.songs.index(now)
            return
        rest = [s for s in self.songs if not (keep and s == now)]
        random.shuffle(rest)
        self.order, self.at = ([now] if keep else []) + rest, 0

    def command(self, action, value):
        with self.lock:
            if action in ("pause", "resume"):
                self.paused = action == "pause"
                if self.player is not None:
                    self.player.pause(self.paused)
            elif action == "repeat":
                self.repeat = bool(value)
            elif action == "shuffle":
                if bool(value) != self.shuffled:
                    self._shuffle(bool(value))
            elif action in ("next", "prev"):
                step = 1 if action == "next" else -1
                if step < 0 and self.player is not None and self.player.position > RESTART:
                    step = 0
                self.target = (self.at + step) % len(self.order)
                self.paused = False
                if self.player is not None:
                    self.player.ended.set()
                self.wake.set()

    def end(self):
        with self.lock:
            self.over = True
            if self.player is not None:
                self.player.ended.set()
        self.wake.set()
        self.join(3)

    def run(self):
        failed = 0
        while not self.over and failed < len(self.order):
            with self.lock:
                if self.over:
                    return
                song = self.order[self.at]
                try:
                    self.player = self.open_song(song)
                    failed = 0
                except Exception as e:     # a damaged or deleted file: the next one
                    logger.warning("jukebox: %s: %s", song, e)
                    self.player, failed = None, failed + 1
            player = self.player
            if player is not None:
                player.join()
            with self.lock:
                if self.over:
                    return
                if self.target is None and player is not None and not player.finished:
                    return                 # somebody else ended it: practising, or another song
                if self.target is None:
                    self.at += 1
                    if self.at >= len(self.order):
                        if not self.repeat:
                            return
                        self.at = 0
                        if self.shuffled:
                            self._shuffle(True, keep=False)
                else:
                    self.at, self.target = self.target, None
                    self.wake.clear()
                    continue
                self.wake.clear()
            if player is not None and self.wake.wait(GAP):
                with self.lock:
                    if self.target is not None:
                        self.at, self.target = self.target, None
                    self.wake.clear()
            while self.paused and not self.over:       # paused between two songs
                self.wake.wait(0.1)

    def state(self):
        with self.lock:
            player = self.player
            return {"song": self.order[min(self.at, len(self.order) - 1)], "paused": self.paused,
                    "position": round(player.position, 1) if player else 0,
                    "seconds": round(player.seconds, 1) if player else 0,
                    "at": self.at + 1, "count": len(self.order), "shuffle": self.shuffled,
                    "repeat": self.repeat, "source": self.source}


jukebox = Jukebox()
