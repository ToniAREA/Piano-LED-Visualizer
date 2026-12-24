"""Ambient lights: slow effects for the LED strip while nobody plays (user picker, «Luces»).

Each effect is a function (phase, count) -> [(red, green, blue)], 0-255, where phase is the
time in seconds multiplied by the speed: effect and speed change at once, without a restart.
It follows the protocol of the animations in lib/functions.py: it runs while
menu.is_animation_running is true, so whatever stops or replaces them does the same here."""
import math
import threading
import time

from lib.functions import calculate_brightness, check_if_led_can_be_overwrite, fastColorWipe
from lib.log_setup import logger
from lib.rpi_drivers import Color

SPEEDS = (0.5, 0.7, 1.0, 1.4, 2.0, 2.8, 4.0, 5.6, 8.0, 11.0)       # speed 1 to 10
DEFAULT_SPEED = 5
FRAME = 0.035

TAU = 2 * math.pi
RAINBOW = ((255, 0, 0), (255, 200, 0), (0, 255, 0), (0, 200, 255), (40, 0, 255), (255, 0, 160))


def _mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def _scale(color, level):
    return tuple(c * level for c in color)


def _cycle(colors, x):
    """The colour at x of an endless band of colours (one turn per unit)."""
    x = x % 1.0 * len(colors)
    k = int(x) % len(colors)
    return _mix(colors[k], colors[(k + 1) % len(colors)], x - int(x))


def _chance(k):
    """A fixed pseudo-random number 0-1 for an integer."""
    return math.sin(k * 12.9898 + 4.1) * 43758.5453 % 1.0


def _noise(x, row):
    """Smooth random curve along x; each row is a different one."""
    k = math.floor(x)
    t = x - k
    t = t * t * (3 - 2 * t)
    a, b = _chance(k + row * 57), _chance(k + 1 + row * 57)
    return a + (b - a) * t


def rainbow(p, n):
    return [_cycle(RAINBOW, i / n + p * 0.05) for i in range(n)]


def breathing(p, n):
    level = 0.15 + 0.85 * (0.5 - 0.5 * math.cos(TAU * p / 10))
    return [_scale(_cycle(RAINBOW, p / 90), level)] * n


def waves(p, n):
    out = []
    for i in range(n):
        v = 0.5 + 0.28 * math.sin(TAU * (i / 58 - p * 0.14)) + 0.22 * math.sin(TAU * (i / 35 + p * 0.09))
        out.append(_mix((0, 14, 80), (0, 200, 210), v * v))
    return out


def aurora(p, n):
    out = []
    for i in range(n):
        hue = 0.5 + 0.5 * math.sin(TAU * (i / 130 + p * 0.03) + 2 * math.sin(p * 0.11))
        level = 0.15 + 0.85 * (0.5 + 0.5 * math.sin(TAU * (i / 70 - p * 0.05) + math.sin(p * 0.2))) ** 2
        out.append(_scale(_mix((0, 230, 110), (130, 30, 230), hue), level))
    return out


def fire(p, n):
    out = []
    for i in range(n):
        v = 0.6 * _noise(i / 9 + p * 0.4, 1) + 0.4 * _noise(p * 2.2, 100 + i // 3)
        out.append(_mix((110, 10, 0), (255, 120, 8), v))
    return out


def stars(p, n):
    out = []
    for i in range(n):
        period = 4 + 5 * _chance(i)
        glow = max(0.0, math.sin(TAU * (p / period + _chance(i + 500)))) ** 14
        out.append(_mix((0, 2, 22), (255, 235, 200), glow))
    return out


def sunset(p, n):
    colors = ((255, 110, 0), (255, 40, 50), (150, 15, 130), (255, 40, 50))
    return [_cycle(colors, i / n * 0.7 + p * 0.02) for i in range(n)]


def comet(p, n):
    tail, way = 34, max(1, n - 1)
    turn = p / 5 % 2.0
    head = turn * way if turn < 1 else (2 - turn) * way
    side = 1 if turn < 1 else -1
    color = _cycle(RAINBOW, p / 40)
    out = []
    for i in range(n):
        behind = (head - i) * side
        level = (1 - behind / tail) ** 2 if 0 <= behind < tail else max(0.0, 1 + behind) if behind < 0 else 0.0
        out.append(_scale(color, level))
    return out


def christmas(p, n):
    colors = ((255, 0, 0), (0, 200, 20), (255, 150, 10))
    out = []
    for i in range(n):
        x = i / 8 + p * 0.25
        edge = min(1.0, math.sin(math.pi * (x % 1.0)) * 2)       # soft gaps between the bulbs
        glow = 0.65 + 0.35 * math.sin(TAU * p / 3 + 2.1 * math.floor(x))
        out.append(_scale(colors[math.floor(x) % 3], edge * glow))
    return out


def warm(p, n):
    return [(255, 135, 40)] * n


# id: (name, function, colours of its button)
EFFECTS = {
    "arcoiris": ("Arcoíris", rainbow, "#ff3b3b,#ffc800,#26d94a,#22b8ff,#5a3cff,#ff3ba8"),
    "respirar": ("Respirar", breathing, "#1b2536,#e5589b,#1b2536"),
    "olas": ("Olas", waves, "#0b2a6b,#17c3cf,#0b2a6b,#17c3cf"),
    "aurora": ("Aurora", aurora, "#0fd27a,#0b3b45,#8a3be8,#0fd27a"),
    "chimenea": ("Chimenea", fire, "#8c1600,#ff7a1a,#b32400,#ff9a2e"),
    "estrellas": ("Estrellas", stars, "#0b1230 45%,#fff1d6 50%,#0b1230 55%"),
    "atardecer": ("Atardecer", sunset, "#ff7a1a,#ff3d4d,#8e1f86"),
    "cometa": ("Cometa", comet, "#12161f 20%,#2f7cff 80%,#dbe9ff 90%,#12161f 91%"),
    "navidad": ("Navidad", christmas,
                "#e0202c 0 17%,#1da83a 0 34%,#f0a51e 0 51%,#e0202c 0 68%,#1da83a 0 85%,#f0a51e 0"),
    "calida": ("Luz cálida", warm, "#ffc27a,#ffb05c"),
}


# «Probar la tira» (admin, Tira LED): a wave of light crosses the whole strip and comes back, each
# time in another colour, faster and faster and then slower again. Seconds of every crossing:
TEST = "prueba"
TEST_TIMES = (6.0, 4.0, 2.6, 1.7, 1.1, 0.8, 1.1, 1.7, 2.6, 4.0)
TEST_COLORS = ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255), (255, 200, 0), (0, 220, 255), (255, 0, 200))
TEST_SECONDS = 2 * sum(TEST_TIMES)         # then it stops by itself


def strip_test(p, n):
    total = sum(TEST_TIMES)
    crossing, p = int(p // total) * len(TEST_TIMES), p % total
    while p >= TEST_TIMES[crossing % len(TEST_TIMES)]:
        p -= TEST_TIMES[crossing % len(TEST_TIMES)]
        crossing += 1
    core, reach = 6, 36                    # LEDs at each side: in the pure colour, and lit at all
    head = p / TEST_TIMES[crossing % len(TEST_TIMES)] * (n - 1 + 2 * reach) - reach
    color, following = TEST_COLORS[crossing % len(TEST_COLORS)], TEST_COLORS[(crossing + 1) % len(TEST_COLORS)]
    out = []
    for i in range(n):
        far = max(0.0, (abs(head - i) - core) / (reach - core))
        # behind the crest the wave turns into the colour that comes next
        out.append(_scale(_mix(color, following, far if i < head else 0), (1 - far) ** 2) if far < 1 else (0, 0, 0))
    return out if crossing % 2 == 0 else out[::-1]


SWEEP_SECONDS = 6.0


def sweep(t, n):
    """The greeting when the piano is switched on, t from 0 to 1: a wave goes to the right and comes
    back once, through every colour of the rainbow each way."""
    reach = max(12, n // 4)
    way, back = (t * 2, False) if t < 0.5 else (t * 2 - 1, True)
    way = way * way * (3 - 2 * way)                       # soft start and end
    head = way * (n - 1 + 2 * reach) - reach
    out = []
    for i in range(n):
        near = max(0.0, 1 - abs(head - i) / reach)
        out.append(_scale(_cycle(RAINBOW, i / n), near * near * (3 - 2 * near)))
    return out[::-1] if back else out


def startup_sweep(ledstrip, ledsettings, menu):
    strip, start = ledstrip.strip, time.monotonic()
    while not (menu.is_animation_running or menu.is_idle_animation_running):
        t = (time.monotonic() - start) / SWEEP_SECONDS
        if t >= 1:
            break
        colors = sweep(t, strip.numPixels())
        if getattr(ledstrip, "reverse", 0):
            colors.reverse()
        _show(ledstrip, ledsettings, colors)
        time.sleep(FRAME)
    else:
        return                                            # another effect has the strip now
    _show(ledstrip, ledsettings, [(0, 0, 0)] * strip.numPixels())


def _show(ledstrip, ledsettings, colors):
    strip = ledstrip.strip
    level = calculate_brightness(ledsettings)
    for i, (r, g, b) in enumerate(colors):
        if check_if_led_can_be_overwrite(i, ledstrip, ledsettings):         # keys being played win
            strip.setPixelColor(i, Color(int(r * level), int(g * level), int(b * level)))
    strip.show()


class Ambient:
    def __init__(self):
        self.effect = None                 # id of the effect that is running
        self.speed = DEFAULT_SPEED
        self._lock = threading.Lock()
        self._thread = None

    def running(self):
        thread = self._thread
        return self.effect if thread is not None and thread.is_alive() else None

    def start(self, effect, state):
        """state: the app state (menu, ledstrip, ledsettings, learning), read at every frame."""
        if effect == TEST:
            self.stop(state)               # it starts from its beginning
        with self._lock:
            if self.running():
                self.effect = effect       # the same thread goes on with the other effect
                return
            menu = state.menu
            menu.is_animation_running = menu.is_idle_animation_running = False
            time.sleep(0.3)                # an animation of the old menu ends, as in stop_animations
            menu.current_animation_name = None
            menu.is_animation_running = True
            self.effect = effect
            self._thread = threading.Thread(target=self._run, args=(state,), daemon=True, name="ambient")
            self._thread.start()

    def stop(self, state):
        with self._lock:
            if self.running():
                state.menu.is_animation_running = False
                self._thread.join(2)

    def _run(self, state):
        phase, last = 0.0, time.monotonic()
        try:
            while state.menu.is_animation_running:
                if getattr(getattr(state, "learning", None), "is_started_midi", False):
                    state.menu.is_animation_running = False
                    break
                now = time.monotonic()
                testing = self.effect == TEST
                phase += min(now - last, 0.5) * (1 if testing else SPEEDS[self.speed - 1])
                if testing and phase >= TEST_SECONDS:
                    state.menu.is_animation_running = False
                    break
                last = now
                self._draw(state.ledstrip, state.ledsettings, phase)
                time.sleep(max(0.005, FRAME - (time.monotonic() - now)))
        except Exception as e:
            logger.warning("ambient lights: %s", e)
            state.menu.is_animation_running = False
        self.effect = None
        try:
            fastColorWipe(state.ledstrip.strip, True, state.ledsettings)
        except Exception as e:
            logger.warning("ambient lights: %s", e)

    def _draw(self, ledstrip, ledsettings, phase):
        effect, count = self.effect, ledstrip.strip.numPixels()
        if effect == TEST:
            colors = strip_test(phase, count)
            if getattr(ledstrip, "reverse", 0):
                colors.reverse()           # it starts at the left of the piano
        else:
            colors = EFFECTS[effect][1](phase, count)
        _show(ledstrip, ledsettings, colors)


ambient = Ambient()
