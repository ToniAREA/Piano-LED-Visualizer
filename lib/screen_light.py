"""Brightness of the Pi's own screen (the backlight in /sys), as a level from 0 to 100.

Level 0 is dim but still readable, so nobody is left in front of a black screen. The curve
is squared because the eye notices small changes much more when the light is low. systemd
keeps the value when the Pi is shut down."""
import glob
import os

BASE = "/sys/class/backlight"
FLOOR = 15 / 255  # part of the full light at level 0


def _device():
    found = sorted(glob.glob(os.path.join(BASE, "*")))
    return found[0] if found else None


def _read(name):
    with open(os.path.join(_device(), name), encoding="ascii") as f:
        return int(f.read())


def get_level():
    """0..100, or None when this machine has no backlight to control."""
    try:
        if _device() is None:
            return None
        light = _read("brightness") / _read("max_brightness")
    except (OSError, ValueError, ZeroDivisionError):
        return None
    return round(100 * max(0.0, (light - FLOOR) / (1 - FLOOR)) ** 0.5)


def set_level(level):
    """Set the light; False when it cannot be changed."""
    level = max(0, min(100, level))
    try:
        if _device() is None:
            return False
        value = round(_read("max_brightness") * (FLOOR + (1 - FLOOR) * (level / 100) ** 2))
        with open(os.path.join(_device(), "brightness"), "w", encoding="ascii") as f:
            f.write(str(value))
    except (OSError, ValueError):
        return False
    return True
