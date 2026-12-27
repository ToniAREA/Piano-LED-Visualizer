"""Touch-screen UI: pages, plus the JSON API for profiles, preferences, favorites and admin PIN."""
import ast
import io
import math
import os
import socket
import sqlite3
import threading
import time
import zipfile

from flask import current_app, flash, jsonify, redirect, render_template, request, send_file, session, url_for

from lib.admin_auth import SERVER_ID
from lib.log_setup import logger
from lib.song_admin import (MAX_UPLOAD_BYTES, SongAdminError, delete_song, rename_entry, safe_song_path,
                            save_upload, songs_root, update_entry)
from lib import backup, net_address, qr, screen_light, song_position, song_preview, song_volume
from lib.ambient import EFFECTS as AMBIENT_EFFECTS, TEST as STRIP_TEST, TEST_SECONDS, SPEEDS as AMBIENT_SPEEDS, ambient
from lib.jukebox import jukebox
from lib.song_catalog import GENRES, load_catalog
from webinterface import webinterface, app_state

_STATUS = {
    "bad_request": 400, "no_profile": 400, "invalid_theme": 400, "invalid_avatar": 400,
    "empty": 400, "too_long": 400, "duplicate": 400, "invalid_pin": 400,
    "wrong_pin": 401, "pin_already_set": 403, "pin_not_set": 403,
    "invalid_song": 400, "invalid_color": 400, "not_found": 404, "locked": 429,
    "exists": 409, "not_midi": 400, "too_large": 400, "invalid_field": 400,
    "song_in_use": 409, "catalog_error": 500, "bad_name": 400,
    "unsupported": 400, "busy": 409, "not_playing": 409, "backup_failed": 500,
    "no_piano": 409, "list_exists": 409, "list_limit": 409, "no_list": 404, "no_songs": 400,
}


def _error(code, **extra):
    body = {"success": False, "error": code}
    body.update(extra)
    return jsonify(body), _STATUS[code]


def _locked():
    return _error("locked", locked_seconds=app_state.admin_auth.locked_seconds())


def _json_body():
    """Return the JSON object body, or None when missing or malformed."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def _current_profile_id():
    """Current profile id, or None (clearing it) when it no longer exists."""
    pid = app_state.current_profile_id
    if pid is None:
        return None
    if app_state.profile_manager.get_prefs(pid) is None:
        app_state.current_profile_id = None
        return None
    return pid


def _is_id(value):
    return isinstance(value, int) and not isinstance(value, bool)


# --- open routes ----------------------------------------------------------
@webinterface.route("/touch/api/profiles", methods=["GET"])
def touch_profiles():
    profiles = app_state.profile_manager.get_profiles_with_prefs()
    return jsonify({"success": True, "profiles": profiles,
                    "current_profile_id": _current_profile_id()})


@webinterface.route("/touch/api/select", methods=["POST"])
def touch_select():
    data = _json_body()
    if data is None or not _is_id(data.get("profile_id")):
        return _error("bad_request")
    pid = data["profile_id"]
    if app_state.profile_manager.get_prefs(pid) is None:
        return _error("not_found")
    if pid != app_state.current_profile_id:
        # The engine skips re-loading a song it already has (and with it the per-user
        # settings, tempo included): forget it so the new user's values are read.
        loaded = getattr(getattr(app_state, "learning", None), "is_loaded_midi", None)
        if loaded is not None and hasattr(loaded, "clear"):
            loaded.clear()
    app_state.current_profile_id = pid
    ambient.stop(app_state)      # somebody is going to play
    return jsonify({"success": True, "current_profile_id": pid})


@webinterface.route("/touch/api/me/prefs", methods=["POST"])
def touch_me_prefs():
    data = _json_body()
    if data is None:
        return _error("bad_request")
    if "note_names" in data and not isinstance(data["note_names"], bool):
        return _error("bad_request")
    pid = _current_profile_id()
    if pid is None:
        return _error("no_profile")
    try:
        app_state.profile_manager.set_prefs(pid, theme=data.get("theme"), avatar=data.get("avatar"),
                                            note_names=data.get("note_names"))
    except ValueError as e:
        code = {"unknown_theme": "invalid_theme", "unknown_avatar": "invalid_avatar"}.get(str(e), "not_found")
        return _error(code)
    return jsonify({"success": True, **app_state.profile_manager.get_prefs(pid)})


@webinterface.route("/touch/api/me/favorites", methods=["GET"])
def touch_me_favorites_get():
    pid = _current_profile_id()
    if pid is None:
        return _error("no_profile")
    return jsonify({"success": True, "favorites": app_state.profile_manager.get_favorites(pid)})


@webinterface.route("/touch/api/me/favorites", methods=["POST"])
def touch_me_favorites_set():
    data = _json_body()
    if data is None or not isinstance(data.get("song_name"), str) or not isinstance(data.get("favorite"), bool):
        return _error("bad_request")
    pid = _current_profile_id()
    if pid is None:
        return _error("no_profile")
    try:
        app_state.profile_manager.set_favorite(pid, data["song_name"], data["favorite"])
    except ValueError:
        return _error("empty")
    except sqlite3.IntegrityError:
        return _error("not_found")
    return jsonify({"success": True, "favorites": app_state.profile_manager.get_favorites(pid)})


@webinterface.route("/touch/api/me/lesson", methods=["POST"])
def touch_me_lesson():
    """Store a course lesson result (1-3 stars); the catalog counts >= 2 as passed."""
    data = _json_body()
    stars = (data or {}).get("stars")
    if data is None or not isinstance(data.get("song"), str) or not _is_id(stars) or not 1 <= stars <= 3:
        return _error("bad_request")
    pid = _current_profile_id()
    if pid is None:
        body, _ = _error("no_profile")
        return body, 409
    song = data["song"]
    if not any(s["file"] == song and s["section"] == "curso" for s in load_catalog(_songs_root())):
        return _error("invalid_song")
    try:
        app_state.profile_manager.mark_lesson(pid, song, stars)
    except ValueError:
        return _error("invalid_song")
    except sqlite3.IntegrityError:
        return _error("not_found")
    return jsonify({"success": True})


@webinterface.route("/touch/api/me/run", methods=["POST"])
def touch_me_run():
    """A song that has just ended: {"song", "whole", "score", "notes", "misses"}. A whole song is
    recorded (the counts are left out where nothing is scored); a section only gets the statistics.
    last_accuracy is the time before this one."""
    data = _json_body() or {}
    song, whole = data.get("song"), data.get("whole")
    counts = [data.get(k) for k in ("score", "notes", "misses")]
    if (not isinstance(song, str) or not isinstance(whole, bool)
            or any(v is not None and (isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < 10**9)
                   for v in counts)):
        return _error("bad_request")
    pid = _current_profile_id()
    if pid is None:
        return _error("no_profile")
    if not any(s["file"] == song for s in load_catalog(_songs_root())):
        return _error("invalid_song")
    pm = app_state.profile_manager
    last = pm.get_run_stats(pid, song)["last_accuracy"]
    if whole:
        try:
            pm.add_run(pid, song, *(counts if None not in counts else ()))
        except sqlite3.IntegrityError:
            return _error("not_found")
    return jsonify({"success": True, **pm.get_run_stats(pid, song), "last_accuracy": last})


# --- admin status / login (unguarded) ---------------------------------------
# Changes on every start, so the system page can tell a restarted server from one
# that never went away (a restart command that failed). Admin sessions are bound to it.
_SERVER_ID = SERVER_ID


@webinterface.route("/touch/api/admin/status", methods=["GET"])
def touch_admin_status():
    auth = app_state.admin_auth
    return jsonify({"success": True, "pin_set": auth.is_pin_set(),
                    "is_admin": auth.is_admin(session), "locked_seconds": auth.locked_seconds(),
                    "server_id": _SERVER_ID})


@webinterface.route("/touch/api/admin/login", methods=["POST"])
def touch_admin_login():
    data = _json_body()
    if data is None or not isinstance(data.get("pin"), str):
        return _error("bad_request")
    auth = app_state.admin_auth
    if not auth.is_pin_set():
        return _error("pin_not_set")
    try:
        ok = auth.login(session, data["pin"])
    except PermissionError:
        return _locked()
    if not ok:
        return _error("wrong_pin")
    return jsonify({"success": True})


@webinterface.route("/touch/api/admin/logout", methods=["POST"])
def touch_admin_logout():
    app_state.admin_auth.logout(session)
    return jsonify({"success": True})


@webinterface.route("/touch/api/admin/first_pin", methods=["POST"])
def touch_admin_first_pin():
    data = _json_body()
    if data is None:
        return _error("bad_request")
    auth = app_state.admin_auth
    if auth.is_pin_set():
        return _error("pin_already_set")
    try:
        auth.set_first_pin(data.get("pin"))
    except ValueError:
        return _error("invalid_pin")
    except PermissionError:  # a PIN appeared between the check and the write
        return _error("pin_already_set")
    auth.grant_session(session)
    return jsonify({"success": True})


# --- admin-only routes (protected by admin_guard prefix) ----------------------
@webinterface.route("/touch/api/admin/change_pin", methods=["POST"])
def touch_admin_change_pin():
    data = _json_body()
    if data is None:
        return _error("bad_request")
    current = data.get("current")
    try:
        app_state.admin_auth.set_pin(data.get("new"), current if isinstance(current, str) else None)
    except ValueError:
        return _error("invalid_pin")
    except PermissionError as e:
        return _locked() if str(e) == "locked" else _error("wrong_pin")
    return jsonify({"success": True})


@webinterface.route("/touch/api/admin/profiles", methods=["POST"])
def touch_admin_create_profile():
    data = _json_body()
    if data is None or not isinstance(data.get("name"), str):
        return _error("bad_request")
    pm = app_state.profile_manager
    try:
        pid = pm.create_profile(data["name"])
    except ValueError as e:
        return _error(str(e) if str(e) in ("empty", "too_long", "duplicate") else "bad_request")
    prefs = pm.get_prefs(pid) or {}
    name = next((p["name"] for p in pm.get_profiles() if p["id"] == pid), None)
    if name is None:
        return _error("not_found")
    profile = {"id": pid, "name": name, **prefs}
    return jsonify({"success": True, "profile": profile})


@webinterface.route("/touch/api/admin/profiles/<int:profile_id>/rename", methods=["POST"])
def touch_admin_rename_profile(profile_id):
    data = _json_body()
    if data is None or not isinstance(data.get("name"), str):
        return _error("bad_request")
    try:
        app_state.profile_manager.rename_profile(profile_id, data["name"])
    except ValueError as e:
        code = str(e)
        return _error(code if code in ("empty", "too_long", "duplicate") else "not_found")
    return jsonify({"success": True})


@webinterface.route("/touch/api/admin/profiles/<int:profile_id>/delete", methods=["POST"])
def touch_admin_delete_profile(profile_id):
    pm = app_state.profile_manager
    if pm.get_prefs(profile_id) is None:
        return _error("not_found")
    pm.delete_profile(profile_id)
    if app_state.current_profile_id == profile_id:
        app_state.current_profile_id = None
    return jsonify({"success": True})


_DEFAULT_PALETTE = [[0, 255, 0], [0, 0, 255], [255, 128, 0], [255, 255, 0],
                    [0, 255, 255], [255, 0, 255], [255, 0, 0], [255, 255, 255]]


def _hand_palette():
    """First 8 entries of hand_colorList from the user settings, else the built-in list."""
    try:
        raw = app_state.usersettings.get_setting_value("hand_colorList")
        colors = ast.literal_eval(raw) if isinstance(raw, str) else raw
        palette = [[int(c) for c in rgb] for rgb in colors[:8]]
        if len(palette) == 8 and all(len(rgb) == 3 for rgb in palette):
            return palette
    except Exception:
        pass
    return [list(c) for c in _DEFAULT_PALETTE]


@webinterface.route("/touch/api/admin/hand_colors", methods=["GET"])
def touch_admin_get_hand_colors():
    pm = app_state.profile_manager
    profiles = [{"id": p["id"], "name": p["name"], "avatar": p["avatar"], **pm.get_hand_colors(p["id"])}
                for p in pm.get_profiles_with_prefs()]
    return jsonify({"success": True, "palette": _hand_palette(), "profiles": profiles})


@webinterface.route("/touch/api/admin/hand_colors", methods=["POST"])
def touch_admin_set_hand_colors():
    data = _json_body()
    if data is None or isinstance(data.get("profile_id"), bool) or not isinstance(data.get("profile_id"), int):
        return _error("bad_request")
    pid = data["profile_id"]
    pm = app_state.profile_manager
    if pm.get_prefs(pid) is None:
        return _error("not_found")
    if "lh" not in data and "rh" not in data:
        return _error("bad_request")
    # A hand left out keeps its stored colour (the page sends only the hand that changed).
    current = pm.get_hand_colors(pid)
    try:
        pm.set_hand_colors(pid, data.get("lh", current["lh"]), data.get("rh", current["rh"]))
    except ValueError as e:
        return _error("invalid_color" if str(e) == "invalid_color" else "not_found")
    if pid == app_state.current_profile_id:
        loaded = getattr(getattr(app_state, "learning", None), "is_loaded_midi", None)
        if loaded is not None and hasattr(loaded, "clear"):
            loaded.clear()
    return jsonify({"success": True})


@webinterface.route("/touch/api/admin/songs/upload", methods=["POST"])
def touch_admin_song_upload():
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        return _error("bad_request")
    data = upload.stream.read(MAX_UPLOAD_BYTES + 1)
    try:
        name = save_upload(_songs_root(), upload.filename, data)
    except SongAdminError as e:
        return _error(e.code)
    return jsonify({"success": True, "song": name})


@webinterface.route("/touch/api/admin/songs/delete", methods=["POST"])
def touch_admin_song_delete():
    data = _json_body()
    if data is None or not isinstance(data.get("song"), str):
        return _error("bad_request")
    name = data["song"]
    root = _songs_root()
    try:
        path = safe_song_path(root, name, (".mid",))
    except SongAdminError as e:
        return _error(e.code)
    was_current = song_is_current(root, path)
    if was_current and song_engine_busy():
        return _error("song_in_use")
    try:
        delete_song(root, name)
    except SongAdminError as e:
        return _error(e.code)
    after_song_removed(name, was_current)
    return jsonify({"success": True})


# --- song clean-up shared with the old UI's remove_song / change_song_name --------------
def song_is_current(root, path):
    """True when the engine's current song is `path` (compared by real path: "x.mid" and a
    link to it inside the folder are the same song)."""
    current = getattr(getattr(app_state, "learning", None), "current_song_name", None)
    return bool(isinstance(current, str) and current and "\0" not in current
                and os.path.realpath(os.path.join(root, current)) == path)


def song_engine_busy():
    """True while any engine thread (loading or playing) is alive."""
    return _engine_threads(getattr(app_state, "learning", None))[1]


def after_song_removed(name, was_current):
    """Forget a deleted song: every profile's rows, the engine's loaded-song cache and,
    when it was the engine's (idle) current song, the engine's reference to it, so the
    practice screen finds no song instead of the deleted one."""
    app_state.profile_manager.forget_song(name)
    learning = getattr(app_state, "learning", None)
    loaded = getattr(learning, "is_loaded_midi", None)
    if isinstance(loaded, dict):
        loaded.pop(name, None)  # its cache file is gone: a re-upload must be parsed again
    if was_current and learning is not None:
        if isinstance(loaded, dict):
            loaded.pop(getattr(learning, "current_song_name", None), None)
        learning.current_song_name = None
        if isinstance(getattr(learning, "song_tracks", None), list):
            learning.song_tracks = []
        notes = getattr(learning, "notes_time", None)
        if isinstance(notes, list):
            notes.clear()


def after_song_renamed(root, old, new):
    """Carry a renamed song's catalog entry and every profile's rows over to the new name."""
    rename_entry(root, old, new)
    app_state.profile_manager.rename_song(old, new)
    learning = getattr(app_state, "learning", None)
    loaded = getattr(learning, "is_loaded_midi", None)
    if isinstance(loaded, dict):
        loaded.pop(old, None)
    if learning is not None and getattr(learning, "current_song_name", None) == old:
        learning.current_song_name = new


@webinterface.route("/touch/api/admin/songs", methods=["GET"])
def touch_admin_song_list():
    """The whole catalog for the songs admin page; unlike /touch/api/songs it needs no
    selected profile (the adult may be on a phone) and carries no favorites or scores."""
    return jsonify({"success": True, "songs": load_catalog(_songs_root())})


@webinterface.route("/touch/api/admin/songs/update", methods=["POST"])
def touch_admin_song_update():
    data = _json_body()
    if data is None or not isinstance(data.get("song"), str) or not isinstance(data.get("fields"), dict):
        return _error("bad_request")
    try:
        song = update_entry(_songs_root(), data["song"], data["fields"])
    except SongAdminError as e:
        return _error(e.code)
    return jsonify({"success": True, "song": song})


MAX_DOWNLOAD_SONGS = 1000


@webinterface.route("/touch/api/admin/songs/download", methods=["POST"])
def touch_admin_song_download():
    """{"songs": [file, ...]}: the .mid itself for one song, a .zip for several."""
    names = (_json_body() or {}).get("songs")
    if not isinstance(names, list) or not 0 < len(names) <= MAX_DOWNLOAD_SONGS:
        return _error("bad_request")
    try:
        paths = {name: safe_song_path(_songs_root(), name, (".mid",)) for name in names}
    except (SongAdminError, TypeError):
        return _error("invalid_song")
    if not all(os.path.isfile(path) for path in paths.values()):
        return _error("not_found")
    if len(paths) == 1:
        (name, path), = paths.items()
        return send_file(path, mimetype="audio/midi", as_attachment=True, download_name=name)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for name, path in paths.items():
            z.write(path, name)
    buffer.seek(0)
    return send_file(buffer, mimetype="application/zip", as_attachment=True, download_name="canciones.zip")


@webinterface.route("/touch/api/admin/backup", methods=["POST"])
def touch_admin_backup():
    try:
        data = backup.make_backup(_songs_root(), app_state.profile_manager.db_path)
    except (OSError, ValueError, sqlite3.Error) as e:
        logger.warning("backup: %s", e)
        return _error("backup_failed")
    return send_file(data, mimetype="application/zip", as_attachment=True,
                     download_name=time.strftime("piano-led-%Y-%m-%d.zip"))


@webinterface.route("/touch/api/admin/address", methods=["GET"])
def touch_admin_address():
    """Where to open the library from a computer in the same network."""
    port = request.environ.get("SERVER_PORT", "80")
    tail = ("" if port == "80" else ":" + port) + url_for("touch_library_page")
    ip = net_address.local_ip()
    url = "http://" + ip + tail if ip else None
    size, path = qr.svg_path(url) if url else (0, "")
    return jsonify({"success": True, "ip": ip, "url": url, "qr": {"size": size, "path": path} if url else None,
                    "name_url": "http://" + socket.gethostname().split(".")[0] + ".local" + tail})


# --- updates from the fork (admin-only via the /touch/api/admin/ prefix) ----------
def _updater():
    """The platform when it can update itself (the Pi), else None (dev machine)."""
    platform = getattr(app_state, "platform", None)
    if isinstance(getattr(platform, "update_check", None), dict) and \
            isinstance(getattr(platform, "update_status", None), dict):
        return platform
    return None


@webinterface.route("/touch/api/admin/update", methods=["GET"])
def touch_admin_update_status():
    platform = _updater()
    if platform is None:
        return jsonify({"success": True, "supported": False})
    return jsonify({"success": True, "supported": True,
                    "check": platform.update_check, "install": platform.update_status})


@webinterface.route("/touch/api/admin/update/check", methods=["POST"])
def touch_admin_update_check():
    platform = _updater()
    if platform is None:
        return _error("unsupported")
    return jsonify({"success": True, "check": platform.check_for_update()})


@webinterface.route("/touch/api/admin/update/install", methods=["POST"])
def touch_admin_update_install():
    platform = _updater()
    if platform is None:
        return _error("unsupported")
    # The service restarts by itself when the update has finished; the screen then reloads.
    if not platform.start_update(restart=True):
        return _error("busy")
    return jsonify({"success": True})


# --- pages --------------------------------------------------------------------
PICKER_THEME = "noche"
THEME_NAMES = {
    "noche": "Noche", "oceano": "Océano", "bosque": "Bosque",
    "atardecer": "Atardecer", "caramelo": "Violeta", "clasico": "Clásico",
}

# The ids kept their first names (saved in every profile); the drawings are only instruments.
AVATAR_NAMES = {
    "gato-piano": "Piano", "perro-trompeta": "Trompeta", "buho-violin": "Violín",
    "oso-tambor": "Tambor", "zorro-guitarra": "Guitarra", "pinguino-saxo": "Saxofón",
    "conejo-flauta": "Flauta", "rana-maracas": "Maracas", "leon-batuta": "Batuta",
    "elefante-tuba": "Tuba", "panda-xilofono": "Xilófono", "pulpo-bateria": "Batería",
    "corchea": "Corchea", "clave-sol": "Clave de sol", "metronomo": "Metrónomo",
    "auriculares": "Auriculares", "teclado": "Teclado", "microfono": "Micrófono",
    "estrella-musical": "Estrella", "cohete-notas": "Cohete",
}


def _themes():
    return [{"id": t, "name": THEME_NAMES[t]} for t in app_state.profile_manager.THEMES]


def _avatars():
    return [{"id": a, "name": AVATAR_NAMES[a]} for a in app_state.profile_manager.AVATARS]


@webinterface.before_request
def _touch_requires_admin_auth():
    # Fail with a readable page when the admin service did not initialise.
    path = request.path
    if (path == "/touch" or path.startswith("/touch/")) and not path.startswith("/touch/api/") \
            and getattr(app_state, "admin_auth", None) is None:
        return ("<!doctype html><meta charset=utf-8><title>Modo táctil no disponible</title>"
                "<h1>Modo táctil no disponible</h1>"
                "<p>El servicio de administración no se ha iniciado. "
                "Reinicia el visualizador o revisa los registros.</p>"), 503
    return None


def _needs_first_pin():
    return not app_state.admin_auth.is_pin_set()


@webinterface.route("/touch/")
@webinterface.route("/touch")  # applied first, so url_for() gives "/touch"
def touch_home():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    profiles = app_state.profile_manager.get_profiles_with_prefs()
    ambient.speed = _ambient_speed()
    effects = [{"id": k, "name": v[0], "colors": v[2]} for k, v in AMBIENT_EFFECTS.items()]
    return render_template("touch/picker.html", theme=PICKER_THEME, profiles=profiles, effects=effects, music=jukebox.state() is not None,
                           ambient={"effect": ambient.running() if ambient.running() in AMBIENT_EFFECTS else None, "speed": ambient.speed, "brightness": _ambient_brightness(),
                                    "names": {e["id"]: e["name"] for e in effects}})


@webinterface.route("/touch/api/admin/strip_test", methods=["POST"])
def touch_admin_strip_test():
    """{"on": true} runs the test wave over the whole strip (it ends by itself), {"on": false} stops it."""
    on = (_json_body() or {}).get("on")
    if not isinstance(on, bool):
        return _error("bad_request")
    if not on:
        if ambient.running() == STRIP_TEST:
            ambient.stop(app_state)
        return jsonify({"success": True})
    calibration = getattr(app_state, "led_calibration", None)
    if getattr(getattr(app_state, "learning", None), "is_started_midi", False) \
            or (calibration is not None and calibration.is_listening()):
        return _error("busy")
    ambient.start(STRIP_TEST, app_state)
    return jsonify({"success": True, "seconds": TEST_SECONDS})


def _ambient_brightness():
    try:
        return int(app_state.ledsettings.led_animation_brightness_percent)
    except (AttributeError, TypeError, ValueError):
        return 50


def _ambient_speed():
    settings = getattr(app_state, "usersettings", None)
    try:
        speed = int(settings.get_setting_value("ambient_speed"))
    except (AttributeError, TypeError, ValueError):
        return ambient.speed
    return speed if 1 <= speed <= len(AMBIENT_SPEEDS) else ambient.speed


@webinterface.route("/touch/api/ambient", methods=["POST"])
def touch_ambient():
    """Lights while nobody plays: {"effect": id} starts or changes it, {"effect": null} turns it
    off, {"speed": 1..10} and {"brightness": 5..100} change how it looks. No PIN: it is on the user picker."""
    data = _json_body() or {}
    if not data or set(data) - {"effect", "speed", "brightness"}:
        return _error("bad_request")
    if "speed" in data:
        speed = data["speed"]
        if isinstance(speed, bool) or not isinstance(speed, int) or not 1 <= speed <= len(AMBIENT_SPEEDS):
            return _error("bad_request")
    if "brightness" in data:
        level = data["brightness"]
        if isinstance(level, bool) or not isinstance(level, int) or not 5 <= level <= 100:
            return _error("bad_request")
    settings = getattr(app_state, "usersettings", None)
    if "brightness" in data:
        app_state.ledsettings.led_animation_brightness_percent = level       # the next frame uses it
        if settings is not None:
            settings.change_setting_value("led_animation_brightness_percent", level)
    if "speed" in data:
        ambient.speed = speed
        if settings is not None:
            settings.change_setting_value("ambient_speed", speed)
    if "effect" in data:
        effect = data["effect"]
        if effect is None:
            ambient.stop(app_state)
        elif not isinstance(effect, str) or effect not in AMBIENT_EFFECTS:
            return _error("bad_request")
        elif getattr(getattr(app_state, "learning", None), "is_started_midi", False):
            return _error("busy")
        else:
            ambient.start(effect, app_state)
    return jsonify({"success": True, "effect": ambient.running(), "speed": ambient.speed,
                    "brightness": _ambient_brightness()})


@webinterface.route("/touch/primer-pin")
def touch_first_pin_page():
    if not _needs_first_pin():
        return redirect(url_for("touch_home"))
    return render_template("touch/first_pin.html", theme=PICKER_THEME)


@webinterface.route("/touch/perfil")
def touch_profile_page():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    pid = _current_profile_id()
    if pid is None:
        return redirect(url_for("touch_home"))
    me = next((p for p in app_state.profile_manager.get_profiles_with_prefs() if p["id"] == pid), None)
    if me is None:
        return redirect(url_for("touch_home"))
    prefs = app_state.profile_manager.get_prefs(pid) or {}
    return render_template("touch/profile.html", theme=me["theme"] or PICKER_THEME, me=me,
                           themes=_themes(), avatars=_avatars(),
                           note_names=prefs.get("note_names", True))


@webinterface.route("/touch/canciones")
def touch_catalog_page():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    pid = _current_profile_id()
    me = next((p for p in app_state.profile_manager.get_profiles_with_prefs() if p["id"] == pid), None) \
        if pid is not None else None
    if me is None:
        return redirect(url_for("touch_home"))
    return render_template("touch/catalog.html", theme=me["theme"] or PICKER_THEME, me=me,
                           genres=GENRES)


@webinterface.route("/touch/practica")
def touch_practice_page():
    ambient.stop(app_state)
    _stop_music()
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    pid = _current_profile_id()
    me = next((p for p in app_state.profile_manager.get_profiles_with_prefs() if p["id"] == pid), None) \
        if pid is not None else None
    if me is None:
        return redirect(url_for("touch_home"))
    song = request.args.get("song", "")
    path = _resolve_song(song)
    if path is None or not os.path.isfile(path):
        flash("No encuentro esa canción", "toast")
        return redirect(url_for("touch_catalog_page"))
    # The engine keeps its parsed copy of each song in Songs/cache/ and cannot load a song
    # without that folder (a fresh or rebuilt Songs folder may not have it).
    try:
        os.makedirs(os.path.join(_songs_root(), "cache"), exist_ok=True)
    except OSError:
        pass  # the engine then reports the failure as before
    meta = next((s for s in load_catalog(_songs_root()) if s["file"] == song), None) or {}
    prefs = app_state.profile_manager.get_prefs(pid) or {}
    title = meta.get("title") or " ".join(os.path.splitext(os.path.basename(song))[0].replace("_", " ").split())
    cfg = {"song": song, "noteNames": prefs.get("note_names", True),
           "lesson": meta.get("section") == "curso", "lessonHands": meta.get("hands"),
           "notesUrl": url_for("touch_song_notes"), "stateUrl": url_for("touch_practice_state"),
           "volume": song_volume.valid(getattr(getattr(app_state, "learning", None), "song_volume", None))}
    return render_template("touch/practice.html", theme=me["theme"] or PICKER_THEME, me=me,
                           title=title, composer=meta.get("composer"), level=meta.get("level"), cfg=cfg)


@webinterface.route("/touch/admin/usuarios")
def touch_admin_users_page():
    # The page holds no secrets; every action it takes goes through the guarded API.
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    return render_template("touch/admin_users.html", theme=PICKER_THEME)


def _has_page(path):
    """True when a GET route exists for path (hub tiles for pages added by later tasks)."""
    try:
        webinterface.url_map.bind("localhost").match(path, method="GET")
        return True
    except Exception:
        return False


@webinterface.route("/touch/admin/")
@webinterface.route("/touch/admin")  # applied first, so url_for() gives "/touch/admin"
def touch_admin_hub_page():
    # Like the users page: no secrets here, the JS asks for the PIN before showing the tiles.
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    ready = {"luces": _has_page("/touch/admin/luces"), "canciones": _has_page("/touch/admin/canciones")}
    return render_template("touch/admin_hub.html", theme=PICKER_THEME, ready=ready, own_screen=_own_screen())


@webinterface.route("/touch/admin/colores")
def touch_admin_colors_page():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    return render_template("touch/admin_colors.html", theme=PICKER_THEME)


@webinterface.route("/touch/admin/luces")
def touch_admin_lights_page():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    return render_template("touch/admin_lights.html", theme=PICKER_THEME, palette=_hand_palette())


@webinterface.route("/touch/admin/sistema")
def touch_admin_system_page():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    return render_template("touch/admin_system.html", theme=PICKER_THEME)


@webinterface.route("/touch/admin/tira")
def touch_admin_strip_page():
    ambient.stop(app_state)      # aligning the strip needs it dark
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    return render_template("touch/admin_tira.html", theme=PICKER_THEME, palette=_hand_palette())


@webinterface.route("/touch/admin/midi")
def touch_admin_midi_page():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    return render_template("touch/admin_midi.html", theme=PICKER_THEME)


@webinterface.route("/touch/admin/red")
def touch_admin_network_page():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    return render_template("touch/admin_red.html", theme=PICKER_THEME)


@webinterface.route("/touch/admin/luces/mas")
def touch_admin_lights_more_page():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    return render_template("touch/admin_luces_mas.html", theme=PICKER_THEME)


@webinterface.route("/touch/admin/canciones")
def touch_admin_songs_page():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    return render_template("touch/admin_songs.html", theme=PICKER_THEME, genres=GENRES)


@webinterface.route("/biblioteca")
def touch_library_page():
    """The library for a computer: its page asks for the PIN before it loads anything."""
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    return render_template("touch/biblioteca.html", theme=PICKER_THEME, genres=GENRES)


# --- song notes -----------------------------------------------------------
_NOTES_LOCK = threading.Lock()
_NOTES_CACHE = {}  # (path, mtime) -> extract_notes() result; at most 8 entries


def _songs_root():
    return songs_root(current_app.config)


def _resolve_song(song):
    """Absolute path of a .mid inside the songs directory, or None when invalid."""
    if not isinstance(song, str) or not song or "\0" in song or os.path.isabs(song) \
            or not song.lower().endswith(".mid"):
        return None
    root = _songs_root()
    path = os.path.realpath(os.path.join(root, song))
    return path if path.startswith(root + os.sep) else None


@webinterface.route("/touch/api/song_notes", methods=["GET"])
def touch_song_notes():
    from lib.song_notes import extract_notes
    song = request.args.get("song", "")
    path = _resolve_song(song)
    if path is None:
        return _error("invalid_song")
    try:
        key = (path, os.path.getmtime(path))
    except OSError:
        return _error("not_found")
    with _NOTES_LOCK:
        result = _NOTES_CACHE.get(key)
    if result is None:
        try:
            result = extract_notes(path)
        except Exception as exc:
            logger.warning("song_notes: cannot parse %s: %s", song, exc)
            return _error("invalid_song")
        with _NOTES_LOCK:
            while len(_NOTES_CACHE) >= 8:
                _NOTES_CACHE.pop(next(iter(_NOTES_CACHE)), None)
            _NOTES_CACHE[key] = result
    return jsonify(dict(result, success=True, song=song))


@webinterface.route("/touch/banco")
def touch_bench_page():
    """Staff rendering benchmark (read-only, always available): scrolls a song and shows fps."""
    pid = _current_profile_id()
    prefs = app_state.profile_manager.get_prefs(pid) if pid is not None else None
    theme = (prefs or {}).get("theme") or PICKER_THEME
    song = request.args.get("song", "")
    if not song:
        files = sorted(s["file"] for s in load_catalog(_songs_root()))
        song = files[0] if files else ""
    try:
        secs = max(5, min(600, int(request.args.get("secs", 60))))
    except ValueError:
        secs = 60
    return render_template("touch/banco.html", theme=theme,
                           cfg={"song": song, "secs": secs,
                                "notesUrl": url_for("touch_song_notes"),
                                "stateUrl": url_for("touch_practice_state")})


def _added(root, name):
    """When a song came to the library, in seconds: the date of its file (editing its data keeps it)."""
    try:
        return int(os.path.getmtime(os.path.join(root, name)))
    except OSError:
        return 0


@webinterface.route("/touch/api/songs", methods=["GET"])
def touch_songs():
    """The catalog for the current profile, with its favorites, best scores and course
    progress (lesson_stars per song, next_lesson = lowest-numbered curso lesson without
    a pass, i.e. without >= 2 stars)."""
    pid = _current_profile_id()
    if pid is None:
        return _error("no_profile")
    pm = app_state.profile_manager
    favorites = set(pm.get_favorites(pid))
    best = pm.get_highscores(pid)
    lessons = pm.get_lessons(pid)
    root = _songs_root()
    songs = [dict(song, favorite=song["file"] in favorites, added=_added(root, song["file"]),
                  best=best.get(song["file"]) or None,  # 0 is the "never played" row
                  lesson_stars=lessons.get(song["file"]))
             for song in load_catalog(root)]
    # Passed = at least 2 stars (the route also stores 1-star rows, which do not count).
    pending = [s for s in songs if s["section"] == "curso" and (s["lesson_stars"] or 0) < 2]
    pending.sort(key=lambda s: (s["lesson"] is None, s["lesson"] or 0, s["file"]))
    return jsonify({"success": True, "songs": songs,
                    "next_lesson": pending[0]["file"] if pending else None})


_NONMETA_CACHE = {}  # single entry: "prefix" -> (song_tracks, len, prefix counts)
_NONMETA_LOCK = threading.Lock()


def _nonmeta_before(tracks, cut):
    """Number of non-meta messages in tracks[:cut] (polled ~10x/s, so the prefix counts
    of the current song_tracks are built once and kept; holding the list itself means
    its id cannot be reused by a new song)."""
    with _NONMETA_LOCK:
        entry = _NONMETA_CACHE.get("prefix")
    if entry is None or entry[0] is not tracks or entry[1] != len(tracks):
        prefix = [0]
        for msg in tracks:
            prefix.append(prefix[-1] + (0 if getattr(msg, "is_meta", False) else 1))
        entry = (tracks, len(tracks), prefix)
        with _NONMETA_LOCK:
            _NONMETA_CACHE["prefix"] = entry
    prefix = entry[2]
    return prefix[max(0, min(int(cut), len(prefix) - 1))]


def _cut_index(learning, percent):
    """Index into song_tracks (meta included) for a start/end percent, as the engine."""
    tracks = getattr(learning, "song_tracks", None) or []
    try:
        return int(float(percent) * len(tracks) / 100)
    except (TypeError, ValueError):
        return 0


def _note_index(learning, percent):
    """Index into notes_time for a percent of song_tracks (counting non-meta messages)."""
    tracks = getattr(learning, "song_tracks", None) or []
    return _nonmeta_before(tracks, _cut_index(learning, percent))


def _engine_threads(learning):
    """(learn_busy, any_busy): is a learn_midi / any engine thread of `learning` alive?

    learning.t alone is not enough: learning_load_song replaces it with the loader
    thread, which ends almost at once (cache, or an early return for a song already
    loaded), while a stopped learn_midi thread may still be winding down in one of its
    sleeps. Starting again then would leave two learn_midi threads playing. So every
    live thread whose target is this object's learn_midi or load_midi counts; t stays
    as a fallback (stubs, or a thread started some other way)."""
    def bound_to(target, name):
        method = getattr(learning, name, None)
        return (getattr(target, "__self__", None) is learning
                and getattr(target, "__func__", None) is not None
                and getattr(target, "__func__", None) is getattr(method, "__func__", None))

    learn = load = False
    for th in threading.enumerate():
        target = getattr(th, "_target", None)
        if target is None or not th.is_alive():
            continue
        learn = learn or bound_to(target, "learn_midi")
        load = load or bound_to(target, "load_midi")
    thread = getattr(learning, "t", None)
    t_alive = bool(thread is not None and thread.is_alive())
    return learn or t_alive, learn or load or t_alive


SOCKET_SEND_MAX = 500   # learning.socket_send beyond this, with nobody reading it ...
SOCKET_SEND_KEEP = 100  # ... is cut down to its newest messages


def _trim_socket_send(learning):
    """The engine appends to learning.socket_send and only the websocket server drains
    it, per connected client. In kiosk use nobody connects, so it would grow for ever:
    keep the newest messages when there are no websocket clients."""
    if getattr(app_state, "websocket_midi_clients", None):
        return
    queue = getattr(learning, "socket_send", None)
    if isinstance(queue, list) and len(queue) > SOCKET_SEND_MAX:
        del queue[:-SOCKET_SEND_KEEP]


@webinterface.route("/touch/api/practice/state", methods=["GET"])
def touch_practice_state():
    """Read-only snapshot of the learning engine, polled by the practice screen."""
    learning = getattr(app_state, "learning", None)
    notes_time = list(getattr(learning, "notes_time", None) or [])
    # The engine starts with current_idx = start_idx, an index into song_tracks that
    # INCLUDES meta messages (lib/learnmidi.py:473), then counts only non-meta ones.
    # So with start_point > 0 the raw value is not a notes_time index: convert the
    # start offset to non-meta messages and add the notes played since.
    raw_idx = int(getattr(learning, "current_idx", 0) or 0)
    tracks = getattr(learning, "song_tracks", None) or []
    start_cut = _cut_index(learning, getattr(learning, "start_point", 0))
    idx = _nonmeta_before(tracks, start_cut) + max(0, raw_idx - start_cut)
    idx = max(0, min(idx, len(notes_time) - 1)) if notes_time else 0
    play_idx = getattr(learning, "play_idx", None)  # exact also after moving or marking
    if play_idx is not None:
        idx = max(0, min(int(play_idx), len(notes_time) - 1)) if notes_time else 0
    pos = float(notes_time[idx]) if notes_time else 0.0
    start_idx = _note_index(learning, getattr(learning, "start_point", 0))
    learn_busy, busy = _engine_threads(learning)
    running = bool(learn_busy and getattr(learning, "is_started_midi", False))
    scores = getattr(learning, "score_manager", None)
    colors = getattr(learning, "hand_colorList", None) or []

    def hand_color(attr):
        i = getattr(learning, attr, 0)
        return list(colors[i]) if isinstance(i, int) and 0 <= i < len(colors) else [255, 255, 255]

    mistakes_total = (len(getattr(learning, "right_hand_mistakes", None) or [])
                      + len(getattr(learning, "left_hand_mistakes", None) or []))
    _trim_socket_send(learning)
    return jsonify({
        "success": True,
        "song": getattr(learning, "current_song_name", None),
        "loading": int(getattr(learning, "loading", 0) or 0),
        "running": running,
        # The song came to its end by itself: a stop or an error clears is_started_midi.
        "ended": bool(not learn_busy and getattr(learning, "is_started_midi", False)),
        "preview": song_preview.playing(),
        "busy": busy,
        "idx": idx,
        "pos": pos,
        "tempo": int(getattr(learning, "set_tempo", 100)),
        "volume": song_volume.valid(getattr(learning, "song_volume", None)),
        "practice": int(getattr(learning, "practice", 0)),
        "hands": int(getattr(learning, "hands", 0)),
        "start_idx": start_idx,
        "from_idx": getattr(learning, "from_idx", start_idx),
        "seek_done": getattr(learning, "seek_done", 0),
        "end_idx": _note_index(learning, getattr(learning, "end_point", 100)),
        "start_point": getattr(learning, "start_point", 0),
        "end_point": getattr(learning, "end_point", 100),
        "score": int(scores.get_score()) if scores else 0,
        "combo": int(scores.get_combo()) if scores else 0,
        "multiplier": int(scores.get_multiplier()) if scores else 1,
        "mistakes_total": mistakes_total,
        "hand_colors": {"R": hand_color("hand_colorR"), "L": hand_color("hand_colorL")},
        "server_time": time.time(),
    })


def _own_screen():
    """True for the browser on the Pi itself, not a phone or a computer in the network."""
    return request.remote_addr in ("127.0.0.1", "::1")


@webinterface.context_processor
def _screen_level():
    def own_screen_level():
        level = screen_light.get_level() if _own_screen() else None
        return "" if level is None else level
    return {"own_screen_level": own_screen_level}


@webinterface.route("/touch/api/screen", methods=["POST"])
def touch_screen_light():
    """{"level": 0..100}: brightness of the Pi's screen (a finger moving up or down on it)."""
    level = (_json_body() or {}).get("level")
    if isinstance(level, bool) or not isinstance(level, (int, float)) or not math.isfinite(level):
        return _error("bad_request")
    if not _own_screen() or not screen_light.set_level(level):
        return _error("unsupported")
    return jsonify({"success": True, "level": max(0, min(100, level))})


def _playing_song():
    """(learning, None), or (None, error) unless this song is playing now."""
    learning = getattr(app_state, "learning", None)
    if not (_engine_threads(learning)[0] and getattr(learning, "is_started_midi", False)
            and getattr(learning, "loading", 0) == 4 and learning.notes_time):
        return None, _error("not_playing")
    return learning, None


def _song_seconds(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return max(0.0, float(value))


@webinterface.route("/touch/api/practice/seek", methods=["POST"])
def touch_practice_seek():
    """{"hold": true} stops the music where it is (a finger on the score); {"pos": seconds}
    goes on from there. seek: the number that the state shows as seek_done once obeyed."""
    data = _json_body()
    pos = _song_seconds((data or {}).get("pos"))
    if data is None or (pos is None and data.get("hold") is not True):
        return _error("bad_request")
    learning, error = _playing_song()
    if error:
        return error
    if pos is None:
        return jsonify({"success": True, "seek": learning.seek(None)})
    cut, wait = song_position.seek_place(learning.song_tracks, learning.notes_time, pos)
    return jsonify({"success": True, "seek": learning.seek(cut, wait)})


def _stop_music():
    jukebox.stop()
    song_preview.stop()


def _music_blocked():
    """Why the piano cannot play by itself now (an error response), or None."""
    if getattr(getattr(app_state, "learning", None), "is_started_midi", False):
        return _error("busy")
    if getattr(getattr(app_state, "midiports", None), "playport", None) is None:
        return _error("no_piano")
    return None


def _play_on_piano(song, root=None):
    """Start a song on the piano; returns its player. Raises when the file cannot be read."""
    learning = getattr(app_state, "learning", None)
    path = os.path.join(root, song) if root else _resolve_song(song)
    return song_preview.play(
        path, song, app_state.midiports,
        volume=lambda: song_volume.valid(getattr(learning, "song_volume", None)),
        interrupted=lambda: bool(getattr(learning, "is_started_midi", False)))


# --- music player: the piano plays by itself, one song after another ----------------
@webinterface.route("/touch/reproductor")
def touch_player_page():
    if _needs_first_pin():
        return redirect(url_for("touch_first_pin_page"))
    learning = getattr(app_state, "learning", None)
    return render_template("touch/player.html", theme=PICKER_THEME, cfg={
        "volume": song_volume.valid(getattr(learning, "song_volume", None))})


@webinterface.route("/touch/api/player", methods=["GET"])
def touch_player_state():
    return jsonify({"success": True, "now": jukebox.state()})


@webinterface.route("/touch/api/player/songs", methods=["GET"])
def touch_player_songs():
    """What can be played: every song (the course lessons are marked), the genres and the lists."""
    songs = [{"file": s["file"], "title": s["title"], "composer": s["composer"], "genre": s["genre"],
              "lesson": s["section"] == "curso"} for s in load_catalog(_songs_root())]
    present = {s["genre"] for s in songs if not s["lesson"]}
    return jsonify({"success": True, "songs": songs, "genres": [g for g in GENRES if g in present],
                    "lists": app_state.profile_manager.get_playlists()})


def _songs_of(source):
    """File names of {"kind": "all"}, {"kind": "genre", "value": name} or {"kind": "list", "value": id}."""
    catalog = load_catalog(_songs_root())
    kind, value = source.get("kind"), source.get("value")
    if kind == "list":
        there = {s["file"] for s in catalog}
        chosen = next((p["songs"] for p in app_state.profile_manager.get_playlists() if p["id"] == value), [])
        return [f for f in chosen if f in there]
    if kind not in ("all", "genre"):
        return []
    return [s["file"] for s in catalog if s["section"] != "curso" and (kind == "all" or s["genre"] == value)]


@webinterface.route("/touch/api/player", methods=["POST"])
def touch_player_command():
    """{"action": "play", "source": {...}, "song": file or null, "shuffle": bool, "repeat": bool};
    {"action": "pause" | "resume" | "next" | "prev" | "stop"}; {"action": "shuffle" | "repeat", "on": bool}."""
    data = _json_body() or {}
    action = data.get("action")
    if action == "play":
        source, song = data.get("source"), data.get("song")
        if not isinstance(source, dict) or not (song is None or isinstance(song, str)):
            return _error("bad_request")
        songs = _songs_of(source)
        if not songs:
            return _error("no_songs")
        if song is not None and song not in songs:
            return _error("invalid_song")
        error = _music_blocked()
        if error:
            return error
        root = _songs_root()           # the player's thread has no request to ask
        jukebox.start(songs, lambda name: _play_on_piano(name, root), shuffle=data.get("shuffle") is True,
                      repeat=data.get("repeat") is not False,
                      source={"kind": source["kind"], "value": source.get("value")}, first=song)
    elif action == "stop":
        _stop_music()
    elif action in ("pause", "resume", "next", "prev", "shuffle", "repeat"):
        if action in ("shuffle", "repeat") and not isinstance(data.get("on"), bool):
            return _error("bad_request")
        if not jukebox.command(action, data.get("on")):
            return _error("not_playing")
    else:
        return _error("bad_request")
    return jsonify({"success": True, "now": jukebox.state()})


@webinterface.route("/touch/api/playlists", methods=["POST"])
def touch_playlists():
    """{"action": "save", "name", "id"?} | {"action": "delete", "id"} | {"action": "add" | "remove",
    "id", "song"}. Answers with all the lists."""
    data, pm = _json_body() or {}, app_state.profile_manager
    action, list_id, song = data.get("action"), data.get("id"), data.get("song")
    if not (_is_id(list_id) or (action == "save" and list_id is None)):
        return _error("bad_request")
    made = list_id
    try:
        if action == "save" and isinstance(data.get("name"), str):
            made = pm.save_playlist(data["name"], list_id)
        elif action == "delete":
            pm.delete_playlist(list_id)
        elif action in ("add", "remove") and isinstance(song, str):
            if action == "add" and not any(s["file"] == song for s in load_catalog(_songs_root())):
                return _error("invalid_song")
            pm.set_in_playlist(list_id, song, action == "add")
        else:
            return _error("bad_request")
    except ValueError as e:
        return _error(str(e))
    return jsonify({"success": True, "id": made, "lists": pm.get_playlists()})


@webinterface.route("/touch/api/preview", methods=["POST"])
def touch_preview():
    """{"song": file} plays it on the piano without leaving the list; {"song": null} stops it."""
    data = _json_body()
    if data is None or "song" not in data:
        return _error("bad_request")
    if data["song"] is None:
        _stop_music()
        return jsonify({"success": True})
    path = _resolve_song(data["song"])
    if path is None or not os.path.isfile(path):
        return _error("invalid_song")
    error = _music_blocked()
    if error:
        return error
    jukebox.stop()
    try:
        seconds = _play_on_piano(data["song"]).seconds
    except Exception as exc:  # mido raises many kinds for a damaged file
        logger.warning("preview: cannot play %s: %s", data["song"], exc)
        return _error("invalid_song")
    return jsonify({"success": True, "seconds": seconds})


@webinterface.route("/touch/api/practice/volume", methods=["POST"])
def touch_practice_volume():
    """{"volume": 10..100}: how loud the piano plays the songs. The same for everybody."""
    volume = (_json_body() or {}).get("volume")
    learning = getattr(app_state, "learning", None)
    if learning is None or isinstance(volume, bool) or not isinstance(volume, int) \
            or not song_volume.LOWEST <= volume <= song_volume.HIGHEST:
        return _error("bad_request")
    learning.set_song_volume(volume)
    return jsonify({"success": True, "volume": learning.song_volume})


@webinterface.route("/touch/api/practice/section", methods=["POST"])
def touch_practice_section():
    """{"mark": "start" | "end", "pos": seconds} puts a flag on the note at pos;
    {"mark": "clear"} removes both. The end flag turns the loop on. A flag on the wrong side
    of the other one removes it."""
    data = _json_body() or {}
    mark, pos = data.get("mark"), _song_seconds(data.get("pos"))
    if mark not in ("start", "end", "clear") or (mark != "clear" and pos is None):
        return _error("bad_request")
    learning, error = _playing_song()
    if error:
        return error
    tracks, times = learning.song_tracks, learning.notes_time
    start, end = _cut_index(learning, learning.start_point), _cut_index(learning, learning.end_point)
    if mark == "clear":
        start, end = 0, len(tracks)
    elif mark == "start":
        start = song_position.start_cut(tracks, times, pos)
        if song_position.end_cut(tracks, times, pos) > end:
            end = len(tracks)
    else:
        end = song_position.end_cut(tracks, times, pos)
        if song_position.start_cut(tracks, times, pos) < start:
            start = 0
    learning.start_point = song_position.percent_of(tracks, start)
    learning.end_point = song_position.percent_of(tracks, end)
    if mark != "start":
        learning.is_loop_active = int(mark == "end")
    pid = _current_profile_id()
    if pid is not None and learning.current_song_name:
        for key, value in (("start", learning.start_point), ("end", learning.end_point),
                           ("loop", learning.is_loop_active)):
            app_state.profile_manager.update_learning_setting(pid, learning.current_song_name, key, value)
    return jsonify({"success": True, "start_point": learning.start_point, "end_point": learning.end_point,
                    "start_idx": _note_index(learning, learning.start_point),
                    "end_idx": _note_index(learning, learning.end_point),
                    "loop": bool(learning.is_loop_active)})


def _register_dev_routes():
    @webinterface.route("/touch/dev/muestrario")
    def touch_dev_sample_sheet():
        return render_template("touch/muestrario.html", theme=PICKER_THEME, themes=_themes(),
                               avatars=_avatars())


if webinterface.debug or os.environ.get("PLV_DEV") == "1":
    _register_dev_routes()
