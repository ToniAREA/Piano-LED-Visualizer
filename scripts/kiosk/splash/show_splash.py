#!/usr/bin/python3
"""Boot picture inside the kiosk while Chromium loads (Chromium's window then covers it).

    show_splash.py IMAGE [SECONDS]

Started in the background by start_kiosk.sh, before cage: waits for cage's Wayland socket
and leaves by itself after SECONDS. Uses the GTK 3 that Raspberry Pi OS desktop ships."""
import os
import socket
import sys
import time

BACKGROUND = b"window { background-color: #141a36; }"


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


def main(image, seconds):
    if not wait_for_display():
        sys.exit("show_splash: no hay pantalla Wayland")
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

    monitor = Gdk.Display.get_default().get_monitor(0).get_geometry()
    picture = GdkPixbuf.Pixbuf.new_from_file_at_scale(image, monitor.width, monitor.height, True)
    style = Gtk.CssProvider()
    style.load_from_data(BACKGROUND)
    window = Gtk.Window()
    window.get_style_context().add_provider(style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    window.set_decorated(False)
    window.add(Gtk.Image.new_from_pixbuf(picture))
    window.connect("destroy", Gtk.main_quit)
    window.fullscreen()
    window.show_all()
    GLib.timeout_add_seconds(seconds, Gtk.main_quit)
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 60)
