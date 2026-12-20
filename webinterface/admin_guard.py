"""Server-side admin guard: every /api/ call needs an admin session unless allowlisted.

Closed list: anything not explicitly open below requires administrator. Fails closed
when ``app_state.admin_auth`` is missing.
"""
from typing import Mapping

from flask import request, session, jsonify

from webinterface import webinterface, app_state

OPEN_SETTINGS = frozenset({
    "learning_load_song", "start_learning_song", "stop_learning_song",
    "change_practice", "change_tempo", "change_hands", "change_mute_hand",
    "learning_start_point", "learning_end_point",
    "set_current_time_as_start_point", "set_current_time_as_end_point",
    "change_wrong_notes", "change_future_notes", "change_learning_loop",
    "number_of_mistakes", "change_left_led_active", "change_right_led_active",
    "start_midi_play", "stop_midi_play", "songs_per_page", "sort_by",
    "download_song", "download_sheet_music",
})

_OPEN_GET = (
    "get_homepage_data", "get_led_power", "get_system_time", "get_settings",
    "get_learning_status", "get_songs", "get_song_list_setting", "get_profiles",
    "get_highscores", "get_current_profile", "get_recording_status",
    "get_colormap_gradients", "get_local_address", "get_sequences",
    "get_steps_list", "get_sequence_setting", "get_idle_animation_settings",
    "get_timezones", "get_ports", "presets", "get_practice_backup_list",
    "get_practice_backup",
)
_OPEN_POST = (
    "set_current_profile", "update_highscore", "set_practice_active",
    "clear_websocket_midi_queue", "save_practice_backup",
)

OPEN_ROUTES = frozenset(
    {("GET", "/api/" + n) for n in _OPEN_GET}
    | {("POST", "/api/" + n) for n in _OPEN_POST}
)

# Touch admin endpoints that must work without a session.
_UNGUARDED_TOUCH = frozenset({
    "/touch/api/admin/login", "/touch/api/admin/status", "/touch/api/admin/first_pin",
    "/touch/api/admin/logout",
})


def _normalize(path: str) -> str:
    # Repeated slashes are not handled here: they rely on Werkzeug routing (merge_slashes or 404).
    if len(path) > 1 and path.endswith("/"):
        path = path[:-1]
    return path


def is_guarded(method: str, path: str) -> bool:
    """True when this request falls under the guard's scope at all."""
    path = _normalize(path)
    if path.startswith("/api/"):
        return True
    if path.startswith("/touch/api/admin/"):
        return path not in _UNGUARDED_TOUCH
    return method.upper() == "POST" and path == "/upload"


def is_request_allowed(method: str, path: str, args: Mapping) -> bool:
    """True when the request needs no admin session (open allowlist or out of scope)."""
    method = method.upper()
    path = _normalize(path)
    if not is_guarded(method, path):
        return True
    if path == "/api/change_setting" and method == "GET":
        return args.get("setting_name") in OPEN_SETTINGS
    if path == "/api/update_visualizer" and method == "GET":
        # The home page polls the update status on load; any other action stays admin-only.
        return args.get("action") == "status"
    return (method, path) in OPEN_ROUTES


@webinterface.before_request
def _admin_guard():
    if is_request_allowed(request.method, request.path, request.args):
        return None
    auth = getattr(app_state, "admin_auth", None)
    if auth is None:
        error = "admin_required"
    elif not auth.is_pin_set():
        error = "pin_not_set"
    elif auth.is_admin(session):
        return None
    else:
        error = "admin_required"
    return jsonify({"success": False, "error": error}), 403
