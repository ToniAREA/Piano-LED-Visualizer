"""The end of a song: its statistics (/touch/api/me/run), the «ended» flag, and the practice
settings that a user keeps from song to song."""
import json
import threading

import pytest

from touch_harness import make_client, make_learning_stub

A, B = "a.mid", "El otoño.mid"


@pytest.fixture
def env(tmp_path):
    from webinterface import webinterface
    client, state = make_client(str(tmp_path))
    songs = tmp_path / "Songs"
    songs.mkdir()
    for f in (A, B):
        (songs / f).write_bytes(b"MThd")
    webinterface.config["PLV_SONGS_DIR"] = str(songs)
    pid = state.profile_manager.create_profile("Ana")
    client.post("/touch/api/select", json={"profile_id": pid})
    yield client, state, pid
    webinterface.config.pop("PLV_SONGS_DIR", None)


def _run(client, song=A, whole=True, **counts):
    r = client.post("/touch/api/me/run", json={"song": song, "whole": whole, **counts})
    return r.status_code, r.get_json()


def test_runs_are_counted_and_compared_with_the_last_time(env):
    client, _, _ = env
    assert _run(client, score=50, notes=8, misses=2)[1] == {"success": True, "plays": 1, "today": 1, "last_accuracy": None}
    _, body = _run(client, score=70, notes=9, misses=1)
    assert (body["plays"], body["last_accuracy"]) == (2, 80)
    _, body = _run(client, song=B)                       # following the beat: nothing is scored
    assert (body["plays"], body["today"], body["last_accuracy"]) == (1, 3, None)
    _, body = _run(client, whole=False, score=1, notes=1, misses=9)   # a section: only the statistics
    assert (body["plays"], body["last_accuracy"]) == (2, 90)


def test_run_rejects_what_it_should(env):
    client, state, _ = env
    assert _run(client, song="no.mid")[0] == 400
    assert _run(client, whole=1)[0] == 400
    assert _run(client, score=-1, notes=1, misses=1)[0] == 400
    assert _run(client, score=True, notes=1, misses=1)[0] == 400
    state.current_profile_id = None
    assert _run(client)[1]["error"] == "no_profile"


def test_runs_follow_the_song(env):
    _, state, pid = env
    pm = state.profile_manager
    pm.add_run(pid, A, 10, 9, 1)
    pm.rename_song(A, "c.mid")
    assert pm.get_run_stats(pid, "c.mid")["plays"] == 1
    pm.forget_song("c.mid")
    assert pm.get_run_stats(pid, "c.mid") == {"plays": 0, "today": 0, "last_accuracy": None}


def test_usual_settings_hold_for_every_song_of_that_user(env):
    _, state, pid = env
    pm = state.profile_manager
    other = pm.create_profile("Luis")
    pm.update_learning_setting(pid, B, "hands", 2)
    pm.update_learning_setting(pid, A, "hands", 1)
    pm.update_learning_setting(pid, A, "future_notes", 1)
    pm.update_learning_setting(pid, A, "tempo", 60)
    b = pm.get_learning_settings(pid, B)
    assert (b["hands"], b["future_notes"], b["tempo"], b["practice"]) == (1, 1, 100, 0)
    assert pm.get_learning_settings(other, A)["hands"] == 0


def test_settings_of_each_song_stay_until_one_is_chosen(env):
    _, state, pid = env
    pm = state.profile_manager
    pm.get_learning_settings(pid, A)
    with pm._connect() as conn:                          # as an older version left them
        conn.execute("UPDATE learning_settings SET hands=2 WHERE song_name=?", (A,))
    assert pm.get_learning_settings(pid, A)["hands"] == 2
    assert pm.get_learning_settings(pid, B)["hands"] == 0


def test_state_tells_a_natural_end_from_a_stop(env):
    client, state, _ = env
    done = threading.Thread(target=lambda: None)
    done.start(); done.join()
    state.learning = make_learning_stub(loading=4, t=done, is_started_midi=True)
    assert client.get("/touch/api/practice/state").get_json()["ended"] is True
    state.learning.is_started_midi = False
    assert client.get("/touch/api/practice/state").get_json()["ended"] is False
