"""The strip is close to the eyes: nothing may drive it above the fixed limit (lib/ledstrip.py)."""
import re
import types
from pathlib import Path

import pytest

from lib import ledstrip

LIMIT = 51          # 20 % of 255


def _strip(percent, monkeypatch):
    values = {"brightness_percent": percent, "led_count": 4, "leds_per_meter": 144, "shift": 0,
              "reverse": 0, "led_gamma": 1, "led_pin": 18, "led_channel": 0}
    sent = []

    class Driver:
        def __init__(self, count, pin, freq, dma, invert, brightness, *rest):
            sent.append(brightness)

        def begin(self):
            pass

        def setBrightness(self, value):
            sent.append(value)

    monkeypatch.setattr(ledstrip, "PixelStrip", Driver)
    monkeypatch.setattr(ledstrip, "ws", types.SimpleNamespace(WS2811_STRIP_GRB=0))
    monkeypatch.setattr(ledstrip.LedStrip, "change_gamma", lambda self, value: None)
    settings = types.SimpleNamespace(get_setting_value=values.get, change_setting_value=values.__setitem__)
    return ledstrip.LedStrip(settings, None), sent


@pytest.mark.parametrize("percent", [1, 50, 100, 500])
def test_the_limit_holds_at_start_and_on_every_change(percent, monkeypatch):
    strip, sent = _strip(percent, monkeypatch)
    for value in (100, 5000, 1, -3, 50):
        strip.change_brightness(value, True)
    strip.change_brightness(1000)
    strip.change_led_count(8, True)
    assert len(sent) == 8 and all(1 <= b <= LIMIT for b in sent)
    assert sent[0] == {1: 1, 50: 25}.get(percent, LIMIT) and sent[-1] == LIMIT


def test_five_percent_steps_are_all_different():
    steps = [ledstrip.strip_brightness(p) for p in range(5, 101, 5)]
    assert steps == sorted(set(steps)) and steps[-1] == LIMIT


def test_no_other_code_talks_to_the_driver_brightness():
    root = Path(__file__).parent.parent
    files = [root / "visualizer.py", *root.glob("lib/*.py"), *root.glob("webinterface/*.py")]
    users = {f.name for f in files if re.search(r"\.setBrightness\(|\bPixelStrip\(", f.read_text(encoding="utf-8"))}
    assert users == {"ledstrip.py"}
