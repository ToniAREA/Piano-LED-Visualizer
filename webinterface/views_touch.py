"""JSON API for the touch-screen UI: profiles, preferences, favorites and admin PIN."""
import sqlite3

from flask import jsonify, request, session

from webinterface import webinterface, app_state

_STATUS = {
    "bad_request": 400, "no_profile": 400, "invalid_theme": 400, "invalid_avatar": 400,
    "empty": 400, "too_long": 400, "duplicate": 400, "invalid_pin": 400,
    "wrong_pin": 401, "pin_already_set": 403, "pin_not_set": 403,
    "not_found": 404, "locked": 429,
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
    app_state.current_profile_id = pid
    return jsonify({"success": True, "current_profile_id": pid})


@webinterface.route("/touch/api/me/prefs", methods=["POST"])
def touch_me_prefs():
    data = _json_body()
    if data is None:
        return _error("bad_request")
    pid = _current_profile_id()
    if pid is None:
        return _error("no_profile")
    try:
        app_state.profile_manager.set_prefs(pid, theme=data.get("theme"), avatar=data.get("avatar"))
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


# --- admin status / login (unguarded) ---------------------------------------
@webinterface.route("/touch/api/admin/status", methods=["GET"])
def touch_admin_status():
    auth = app_state.admin_auth
    return jsonify({"success": True, "pin_set": auth.is_pin_set(),
                    "is_admin": auth.is_admin(session), "locked_seconds": auth.locked_seconds()})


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
        auth.set_pin(data.get("pin"))
    except ValueError:
        return _error("invalid_pin")
    except PermissionError:  # a PIN appeared between the check and the write
        return _error("pin_already_set")
    auth.login(session, data["pin"])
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
    profile = {"id": pid, "name": next(p["name"] for p in pm.get_profiles() if p["id"] == pid), **prefs}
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
