#!/usr/bin/python3
"""Boot animation inside the kiosk while Chromium loads.

    show_splash.py FOLDER [SECONDS]
    show_splash.py --preload          reads the kiosk's programs into memory, so they open sooner

FOLDER has arranque.png and luz-00..27.png (see dibujar.py). Started in the background by
start_kiosk.sh, before cage: waits for cage's Wayland socket and leaves by itself after
SECONDS. Chromium opens on top with an empty grey window: the animation comes back over it
for COVER_MS, until the page is drawn. Uses the GTK 3 that Raspberry Pi OS desktop ships."""
import math
import os
import socket
import sys
import time

BACKGROUND = b"window { background-color: #0f1218; }"
LEDS, LEFT, STEP, LED_Y = 28, 100, 600 / 28, 262  # as in dibujar.py
LIGHT_LEFT, LIGHT_TOP = 45, 45
WIDTH, HEIGHT = 800, 480
COVER_MS = 2000


def brightness(led, seconds):
    """0..1: the light goes along the strip and back in 4 s, as in piano-led.script."""
    head = (LEDS + 1) * (1 - math.cos(seconds * math.pi / 2)) / 2 - 1
    return max(0.0, 1 - abs(led - head) / 7) ** 2


def wait_for_display(seconds=30):
    """GTK does not retry a failed connection, so wait until the socket really accepts one."""
    path = os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ.get("WAYLAND_DISPLAY", "wayland-0"))
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_UNIX) as s:
            try:
                s.connect(path)
                return True
            except OSError:
                time.sleep(0.05)
    return False


def preload():
    """While the boot picture is still on: the files that cage, this window and Chromium need."""
    import glob
    import shutil
    import subprocess
    files = []
    for program in (shutil.which("cage"), "/usr/lib/chromium/chromium"):
        if program and os.path.exists(program):
            out = subprocess.run(["ldd", program], capture_output=True, text=True, check=False).stdout
            files += [word for word in out.split() if word.startswith("/")] + [program]
    for pattern in ("dri/vc4_dri.so", "libgallium*.so", "libEGL_mesa.so.0", "libgtk-3.so.0", "libgdk-3.so.0"):
        files[:0] = glob.glob("/usr/lib/*-linux-gnu*/" + pattern)
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk  # noqa: F401  (only to have it in memory)
    for name in dict.fromkeys(files):
        with open(name, "rb") as f:
            while f.read(1 << 20):
                pass


def main(folder, seconds):
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib

    def load(name):
        return GdkPixbuf.Pixbuf.new_from_file(os.path.join(folder, name))

    picture = load("arranque.png")
    lights = [load(f"luz-{i:02d}.png") for i in range(LEDS)]
    if not wait_for_display():
        sys.exit("show_splash: no hay pantalla Wayland")
    # Only now: importing Gtk connects to the display, and it does not try again.
    from gi.repository import Gtk
    start = time.monotonic()
    image = Gtk.Image()

    def draw():
        # Plain pixbufs: drawing with cairo would need python3-gi-cairo, which is not always there.
        frame = picture.copy()
        for i, light in enumerate(lights):
            alpha = round(255 * brightness(i, time.monotonic() - start))
            if alpha:
                x, y = round(LEFT + STEP * (i + 0.5) - LIGHT_LEFT), LED_Y - LIGHT_TOP
                light.composite(frame, x, y, light.get_width(), light.get_height(), x, y, 1, 1,
                                GdkPixbuf.InterpType.NEAREST, alpha)
        w, h = image.get_allocated_width(), image.get_allocated_height()
        ratio = min(w / WIDTH, h / HEIGHT)
        if w > 1 and ratio != 1:
            frame = frame.scale_simple(round(WIDTH * ratio), round(HEIGHT * ratio), GdkPixbuf.InterpType.BILINEAR)
        image.set_from_pixbuf(frame)
        return True

    style = Gtk.CssProvider()
    style.load_from_data(BACKGROUND)

    def new_window():
        window = Gtk.Window()
        window.get_style_context().add_provider(style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        window.set_decorated(False)
        window.connect("delete-event", Gtk.main_quit)
        return window

    first = new_window()
    first.add(image)
    draw()
    first.fullscreen()
    first.show_all()
    print(f"show_splash: visible a los {time.monotonic():.1f} s", file=sys.stderr, flush=True)

    def on_active(window, _param):
        # The first window loses the focus when Chromium's appears.
        if window.is_active() or not window.was_active:
            window.was_active = window.is_active()
            return
        window.disconnect(handler)
        cover = new_window()
        window.remove(image)
        cover.add(image)
        cover.fullscreen()
        cover.show_all()
        GLib.timeout_add(COVER_MS, Gtk.main_quit)

    first.was_active = first.is_active()
    handler = first.connect("notify::is-active", on_active)
    GLib.timeout_add(40, draw)
    GLib.timeout_add_seconds(seconds, Gtk.main_quit)
    Gtk.main()


if __name__ == "__main__":
    if sys.argv[1] == "--preload":
        sys.exit(preload())
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 60)
