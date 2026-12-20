"""Flask test harness for the touch-screen learning mode."""
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def make_client(tmp_path: str):
    """Return (FlaskClient, AppState) wired to throw-away state under tmp_path."""
    from lib.admin_auth import AdminAuth
    from lib.profile_manager import ProfileManager
    from webinterface import webinterface, app_state

    app_state.menu = types.SimpleNamespace(last_activity=0, is_idle_animation_running=False)
    app_state.profile_manager = ProfileManager(
        db_path=f"{tmp_path}/profiles.db", songs_dir=f"{tmp_path}/Songs")
    app_state.current_profile_id = None
    app_state.admin_auth = AdminAuth(data_dir=str(tmp_path))
    webinterface.config["TESTING"] = True
    return webinterface.test_client(), app_state
