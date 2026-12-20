"""Flask test harness for the touch-screen learning mode."""
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def make_learning_stub(**overrides):
    """Idle stand-in for LearnMIDI with the attributes the practice state reads."""
    stub = types.SimpleNamespace(
        loading=0, t=None, is_started_midi=False, notes_time=[], song_tracks=[],
        current_idx=0, set_tempo=100, practice=0, hands=0, start_point=0, end_point=100,
        score_manager=types.SimpleNamespace(
            get_score=lambda: 0, get_combo=lambda: 0, get_multiplier=lambda: 1),
        right_hand_mistakes=[], left_hand_mistakes=[],
        hand_colorList=[[0, 255, 0], [0, 0, 255], [255, 128, 0]], hand_colorR=0, hand_colorL=1)
    for key, value in overrides.items():
        setattr(stub, key, value)
    return stub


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
    app_state.learning = make_learning_stub()
    webinterface.config["TESTING"] = True
    return webinterface.test_client(), app_state
