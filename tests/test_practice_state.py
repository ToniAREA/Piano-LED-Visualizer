"""Practice-state endpoint and own-profile-only highscores."""
import types

import pytest

from touch_harness import make_client, make_learning_stub

URL = "/touch/api/practice/state"


@pytest.fixture
def env(tmp_path):
    client, state = make_client(str(tmp_path))
    return client, state


class _Alive:
    def is_alive(self):
        return True


def test_state_idle(env):
    client, _ = env
    body = client.get(URL).get_json()
    assert body["success"] is True
    assert body["loading"] == 0 and body["running"] is False
    assert body["song"] is None and body["pos"] == 0.0 and body["mistakes_total"] == 0
    assert "mistakes" not in body  # positions are not used by the screen
    assert body["hand_colors"] == {"R": [0, 255, 0], "L": [0, 0, 255]}


def test_state_running_fields(env):
    client, state = env
    state.learning = make_learning_stub(
        notes_time=[0.0, 0.5, 1.0], current_idx=1, t=_Alive(), is_started_midi=True,
        current_song_name="a.mid", set_tempo=80, practice=1, hands=2,
        song_tracks=[types.SimpleNamespace(is_meta=True), types.SimpleNamespace(is_meta=False),
                     types.SimpleNamespace(is_meta=False), types.SimpleNamespace(is_meta=False)],
        start_point=50, end_point=100,
        score_manager=types.SimpleNamespace(
            get_score=lambda: 120, get_combo=lambda: 4, get_multiplier=lambda: 2),
        right_hand_mistakes=[0.9, 0.1], left_hand_mistakes=[0.5])
    body = client.get(URL).get_json()
    assert body["running"] is True and body["pos"] == 0.5 and body["idx"] == 1
    assert (body["score"], body["combo"], body["multiplier"]) == (120, 4, 2)
    assert (body["song"], body["tempo"], body["practice"], body["hands"]) == ("a.mid", 80, 1, 2)
    assert body["mistakes_total"] == 3
    assert body["start_idx"] == 1 and body["end_idx"] == 3
    assert body["start_point"] == 50 and body["end_point"] == 100
    assert isinstance(body["server_time"], float)


def test_state_reports_error(env):
    client, state = env
    state.learning = make_learning_stub(loading=5)
    res = client.get(URL)
    assert res.status_code == 200 and res.get_json()["loading"] == 5


def test_state_open_without_pin(env):
    client, _ = env
    assert client.get(URL).status_code == 200


def test_state_counts_mistakes_and_clamps_idx(env):
    client, state = env
    state.learning = make_learning_stub(
        notes_time=[0.0, 2.0], current_idx=9, right_hand_mistakes=[float(i) for i in range(80)])
    body = client.get(URL).get_json()
    assert body["pos"] == 2.0
    assert body["mistakes_total"] == 80


def test_update_highscore_own_profile_only(env):
    client, state = env
    mine = state.profile_manager.create_profile("Ana")
    other = state.profile_manager.create_profile("Beto")
    state.current_profile_id = mine

    def post(pid):
        return client.post("/api/update_highscore",
                           json={"profile_id": pid, "song_name": "a.mid", "score": 10})

    res = post(other)
    assert res.status_code == 403
    assert res.get_json() == {"success": False, "error": "not_current_profile"}
    assert post(mine).status_code == 200
    with client.session_transaction() as sess:
        state.admin_auth.grant_session(sess)
    assert post(other).status_code == 200


def test_state_idx_with_start_point_and_meta_messages(env):
    client, state = env
    meta, note = types.SimpleNamespace(is_meta=True), types.SimpleNamespace(is_meta=False)
    # 10 messages, 4 of them meta among the first 5; start_point 50 -> engine cut = 5
    tracks = [meta, note, meta, meta, meta, note, note, note, note, note]
    state.learning = make_learning_stub(
        notes_time=[float(i) for i in range(6)], song_tracks=tracks,
        start_point=50, end_point=100, t=_Alive(), is_started_midi=True,
        current_idx=7)  # engine raw: 5 (cut) + 2 notes played
    body = client.get(URL).get_json()
    # non-meta before the cut = 1, plus 2 played -> notes_time index 3
    assert body["idx"] == 3 and body["pos"] == 3.0
    assert body["start_idx"] == 1
    state.learning.current_idx = 5  # just started
    assert client.get(URL).get_json()["idx"] == 1


class _Dead:
    def is_alive(self):
        return False


def test_state_reports_busy_engine_thread(env):
    client, state = env
    assert client.get(URL).get_json()["busy"] is False
    # Stopped (is_started_midi False) but the old learn_midi thread has not ended yet.
    state.learning = make_learning_stub(t=_Alive(), is_started_midi=False)
    body = client.get(URL).get_json()
    assert body["busy"] is True and body["running"] is False
    state.learning = make_learning_stub(t=_Dead(), is_started_midi=True)
    body = client.get(URL).get_json()
    assert body["busy"] is False and body["running"] is False


def test_select_other_profile_forgets_loaded_song(env):
    client, state = env
    a = state.profile_manager.create_profile("Ana")
    b = state.profile_manager.create_profile("Beto")
    state.learning = make_learning_stub(is_loaded_midi={"a.mid": True})
    assert client.post("/touch/api/select", json={"profile_id": a}).status_code == 200
    assert state.learning.is_loaded_midi == {}  # a different user: reload with their settings
    state.learning.is_loaded_midi["a.mid"] = True
    assert client.post("/touch/api/select", json={"profile_id": a}).status_code == 200
    assert state.learning.is_loaded_midi == {"a.mid": True}  # same user: kept
    assert client.post("/touch/api/select", json={"profile_id": b}).status_code == 200
    assert state.learning.is_loaded_midi == {}
    # A stub engine without the attribute does not break the selection.
    state.learning = make_learning_stub()
    assert client.post("/touch/api/select", json={"profile_id": a}).status_code == 200


def test_state_busy_sees_learn_thread_after_t_was_replaced(env):
    """learning_load_song replaces learning.t; a stopping learn_midi thread still counts."""
    import threading
    client, state = env
    release = threading.Event()

    class Engine(types.SimpleNamespace):
        def learn_midi(self):
            release.wait(5)

        def load_midi(self, song):
            pass

    engine = Engine(**vars(make_learning_stub(t=_Dead(), is_started_midi=False)))
    state.learning = engine
    th = threading.Thread(target=engine.learn_midi)
    th.start()
    try:
        body = client.get(URL).get_json()
        assert body["busy"] is True and body["running"] is False
        engine.is_started_midi = True
        assert client.get(URL).get_json()["running"] is True
    finally:
        release.set()
        th.join(5)
    body = client.get(URL).get_json()
    assert body["busy"] is False and body["running"] is False


def test_state_natural_end_leaves_engine_not_running(env):
    """learn_midi returns at the natural end with is_started_midi still True: the thread is
    dead, so the state is neither running nor busy (the screen then sends a stop before
    starting again, or start_learning_song would return at its guard)."""
    client, state = env
    state.learning = make_learning_stub(
        t=_Dead(), is_started_midi=True, loading=4, current_song_name="a.mid",
        notes_time=[0.0, 1.0, 2.0], current_idx=3)
    body = client.get(URL).get_json()
    assert body["running"] is False and body["busy"] is False
    assert body["loading"] == 4 and body["idx"] == 2


def test_state_trims_socket_send_without_websocket_clients(env):
    client, state = env
    state.learning = make_learning_stub(socket_send=[str(i) for i in range(501)])
    state.websocket_midi_clients = set()
    client.get(URL)
    assert state.learning.socket_send == [str(i) for i in range(401, 501)]  # newest 100
    state.learning.socket_send[:] = [str(i) for i in range(500)]
    client.get(URL)
    assert len(state.learning.socket_send) == 500  # at the limit: untouched


def test_state_keeps_socket_send_with_websocket_clients(env):
    client, state = env
    state.learning = make_learning_stub(socket_send=[str(i) for i in range(800)])
    state.websocket_midi_clients = {object()}
    try:
        client.get(URL)
        assert len(state.learning.socket_send) == 800  # a client drains it
    finally:
        state.websocket_midi_clients = set()


def test_state_without_socket_send_attribute(env):
    client, state = env
    state.learning = make_learning_stub()
    if hasattr(state.learning, "socket_send"):
        del state.learning.socket_send
    assert client.get(URL).status_code == 200


def test_nonmeta_prefix_counts_follow_the_song():
    from webinterface.views_touch import _nonmeta_before
    meta, note = types.SimpleNamespace(is_meta=True), types.SimpleNamespace(is_meta=False)
    a = [meta, note, note, meta, note]
    assert [_nonmeta_before(a, c) for c in range(6)] == [0, 0, 1, 2, 2, 3]
    assert _nonmeta_before(a, 99) == 3 and _nonmeta_before(a, -1) == 0
    b = [note, note]  # another song: not served from a's counts
    assert _nonmeta_before(b, 2) == 2
    a.append(note)    # same list, grown
    assert _nonmeta_before(a, 6) == 4


def test_update_highscore_without_admin_auth_is_denied(env):
    client, state = env
    mine = state.profile_manager.create_profile("Ana")
    other = state.profile_manager.create_profile("Beto")
    state.current_profile_id = mine
    saved = state.admin_auth
    state.admin_auth = None
    try:
        res = client.post("/api/update_highscore",
                          json={"profile_id": other, "song_name": "a.mid", "score": 10})
        assert res.status_code == 403
        assert res.get_json()["error"] == "not_current_profile"
        assert client.post("/api/update_highscore",
                           json={"profile_id": mine, "song_name": "a.mid", "score": 10}).status_code == 200
    finally:
        state.admin_auth = saved
