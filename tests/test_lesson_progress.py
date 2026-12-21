"""Per-user course progress: lesson_progress table, /touch/api/me/lesson, the catalog
fields (lesson_stars, next_lesson), the catalog badges and the practice summary hook."""
import json
import os

import pytest

from touch_harness import ROOT, make_client

STATIC = os.path.join(ROOT, "webinterface", "static", "touch")
SAMPLE = os.path.join(ROOT, "Songs", "Right_Here_Waiting.mid")

L1, L2, L3 = "Lección 01 - Do, Re, Mi.mid", "Lección 02 - Cinco dedos.mid", "Lección 03 - Tres.mid"
SONG = "Para Elisa.mid"


def _lesson(file, n):
    return {"file": file, "title": f"Lección {n}", "section": "curso", "lesson": n, "level": 1, "hands": 1}


@pytest.fixture
def env(tmp_path):
    from webinterface import webinterface
    client, state = make_client(str(tmp_path))
    songs = tmp_path / "Songs"
    songs.mkdir()
    # Listed out of order: «Siguiente» follows the lesson number, not the file order.
    entries = [_lesson(L3, 3), {"file": SONG, "title": "Para Elisa", "section": "repertorio"},
               _lesson(L1, 1), _lesson(L2, 2)]
    for e in entries:
        (songs / e["file"]).write_bytes(b"MThd")
    (songs / "catalog.json").write_text(json.dumps({"version": 1, "songs": entries}), encoding="utf-8")
    webinterface.config["PLV_SONGS_DIR"] = str(songs)
    yield client, state
    webinterface.config.pop("PLV_SONGS_DIR", None)


def _select(client, state, name):
    pid = state.profile_manager.create_profile(name)
    assert client.post("/touch/api/select", json={"profile_id": pid}).status_code == 200
    return pid


def _songs(client):
    r = client.get("/touch/api/songs")
    assert r.status_code == 200
    data = r.get_json()
    return {s["file"]: s for s in data["songs"]}, data["next_lesson"]


# --- ProfileManager -------------------------------------------------------
def test_mark_and_get_per_profile(tmp_path):
    from lib.profile_manager import ProfileManager
    pm = ProfileManager(db_path=str(tmp_path / "p.db"))
    toni, dani = pm.create_profile("Toni"), pm.create_profile("Dani")
    pm.mark_lesson(toni, L3, 2)
    assert pm.get_lessons(toni) == {L3: 2}
    assert pm.get_lessons(dani) == {}


def test_keeps_max_stars(tmp_path):
    from lib.profile_manager import ProfileManager
    pm = ProfileManager(db_path=str(tmp_path / "p.db"))
    pid = pm.create_profile("Dani")
    pm.mark_lesson(pid, L1, 3)
    pm.mark_lesson(pid, L1, 2)
    assert pm.get_lessons(pid) == {L1: 3}
    pm.mark_lesson(pid, L2, 2)
    pm.mark_lesson(pid, L2, 3)
    assert pm.get_lessons(pid) == {L1: 3, L2: 3}


def test_song_name_kept_verbatim_and_first_pass_date_kept(tmp_path):
    import sqlite3
    from lib.profile_manager import ProfileManager
    pm = ProfileManager(db_path=str(tmp_path / "p.db"))
    pid = pm.create_profile("Dani")
    with pytest.raises(ValueError):
        pm.mark_lesson(pid, "", 2)
    pm.mark_lesson(pid, " Lección 1.mid ", 2)
    assert pm.get_lessons(pid) == {" Lección 1.mid ": 2}
    with sqlite3.connect(pm.db_path) as conn:
        conn.execute("UPDATE lesson_progress SET passed_at='2026-01-01 10:00:00'")
    pm.mark_lesson(pid, " Lección 1.mid ", 3)
    with sqlite3.connect(pm.db_path) as conn:
        row = conn.execute("SELECT stars, passed_at FROM lesson_progress").fetchone()
    assert row == (3, "2026-01-01 10:00:00")


def test_forget_song_clears_progress(tmp_path):
    from lib.profile_manager import ProfileManager
    pm = ProfileManager(db_path=str(tmp_path / "p.db"))
    a, b = pm.create_profile("A"), pm.create_profile("B")
    pm.mark_lesson(a, L1, 2)
    pm.mark_lesson(b, L1, 3)
    pm.mark_lesson(a, L2, 2)
    pm.forget_song(L1)
    assert pm.get_lessons(a) == {L2: 2}
    assert pm.get_lessons(b) == {}


def test_rename_song_moves_progress(tmp_path):
    from lib.profile_manager import ProfileManager
    pm = ProfileManager(db_path=str(tmp_path / "p.db"))
    a = pm.create_profile("A")
    pm.mark_lesson(a, L1, 2)
    pm.rename_song(L1, "Lección 01 - Nueva.mid")
    assert pm.get_lessons(a) == {"Lección 01 - Nueva.mid": 2}


def test_deleting_profile_removes_its_progress(tmp_path):
    from lib.profile_manager import ProfileManager
    pm = ProfileManager(db_path=str(tmp_path / "p.db"))
    a = pm.create_profile("A")
    pm.mark_lesson(a, L1, 2)
    pm.delete_profile(a)
    b = pm.create_profile("B")
    assert pm.get_lessons(a) == {} and pm.get_lessons(b) == {}


# --- route ----------------------------------------------------------------
def test_route_requires_current_profile(env):
    client, state = env
    r = client.post("/touch/api/me/lesson", json={"song": L1, "stars": 2})
    assert r.status_code == 409 and r.get_json()["error"] == "no_profile"
    toni = _select(client, state, "Toni")
    assert client.post("/touch/api/me/lesson", json={"song": L1, "stars": 2}).get_json() == {"success": True}
    # The body names no profile: Dani, now current, cannot mark Toni's lesson.
    dani = _select(client, state, "Dani")
    r = client.post("/touch/api/me/lesson", json={"song": L2, "stars": 3, "profile_id": toni})
    assert r.status_code == 200
    assert state.profile_manager.get_lessons(toni) == {L1: 2}
    assert state.profile_manager.get_lessons(dani) == {L2: 3}


def test_route_rejects_non_course_song(env):
    client, state = env
    pid = _select(client, state, "Dani")
    for song in (SONG, "No existe.mid"):
        r = client.post("/touch/api/me/lesson", json={"song": song, "stars": 3})
        assert r.status_code == 400 and r.get_json()["error"] == "invalid_song", song
    for bad in ({"song": L1, "stars": 0}, {"song": L1, "stars": 4}, {"song": L1, "stars": "2"},
                {"song": L1, "stars": True}, {"song": L1, "stars": 2.0}, {"song": 5, "stars": 2},
                {"song": L1}, [L1, 2]):
        r = client.post("/touch/api/me/lesson", json=bad)
        assert r.status_code == 400 and r.get_json()["error"] == "bad_request", bad
    assert state.profile_manager.get_lessons(pid) == {}


def test_route_is_open_for_the_child(env):
    """No admin session: the route works (like /touch/api/me/favorites)."""
    from webinterface.admin_guard import is_request_allowed
    assert is_request_allowed("POST", "/touch/api/me/lesson", {})
    client, state = env
    _select(client, state, "Dani")
    assert client.post("/touch/api/me/lesson", json={"song": L1, "stars": 2}).status_code == 200


def test_songs_lists_lesson_stars_and_next(env):
    client, state = env
    _select(client, state, "Toni")
    songs, nxt = _songs(client)
    assert nxt == L1
    assert all(s["lesson_stars"] is None for s in songs.values())
    client.post("/touch/api/me/lesson", json={"song": L1, "stars": 3})
    songs, nxt = _songs(client)
    assert songs[L1]["lesson_stars"] == 3 and nxt == L2
    # Skipping ahead is allowed (nothing is locked); «Siguiente» stays on the lowest gap.
    client.post("/touch/api/me/lesson", json={"song": L3, "stars": 2})
    songs, nxt = _songs(client)
    assert songs[L3]["lesson_stars"] == 2 and nxt == L2
    assert songs[SONG]["lesson_stars"] is None
    # Another profile starts from lesson 1.
    _select(client, state, "Dani")
    songs, nxt = _songs(client)
    assert nxt == L1 and songs[L1]["lesson_stars"] is None


def test_one_star_is_stored_but_not_a_pass(env):
    client, state = env
    pid = _select(client, state, "Dani")
    assert client.post("/touch/api/me/lesson", json={"song": L1, "stars": 1}).status_code == 200
    songs, nxt = _songs(client)
    assert songs[L1]["lesson_stars"] == 1 and nxt == L1
    client.post("/touch/api/me/lesson", json={"song": L1, "stars": 2})
    songs, nxt = _songs(client)
    assert state.profile_manager.get_lessons(pid) == {L1: 2} and nxt == L2


def test_next_none_when_all_passed(env):
    client, state = env
    _select(client, state, "Dani")
    for f in (L1, L2, L3):
        assert client.post("/touch/api/me/lesson", json={"song": f, "stars": 2}).status_code == 200
    songs, nxt = _songs(client)
    assert nxt is None
    assert [songs[f]["lesson_stars"] for f in (L1, L2, L3)] == [2, 2, 2]


# --- pages ----------------------------------------------------------------
def _read(name):
    with open(os.path.join(STATIC, name), encoding="utf-8") as f:
        return f.read()


def test_catalog_template_renders_badge_bindings(env):
    client, state = env
    assert client.post("/touch/api/admin/first_pin", json={"pin": "1234"}).status_code == 200
    _select(client, state, "Dani")
    html = client.get("/touch/canciones").get_data(as_text=True)
    assert "lessonState(s) === 'done'" in html and "lessonState(s) === 'next'" in html
    assert ">Siguiente<" in html and "✓" in html
    assert 'x-text="lessonStarsOn(s)"' in html
    assert "x-html" not in html
    js = _read("catalog.js")
    assert "res.data.next_lesson" in js


def test_practice_page_says_whether_song_is_a_lesson(env, tmp_path):
    import shutil
    from urllib.parse import quote
    client, state = env
    songs = tmp_path / "Songs"
    shutil.copy(SAMPLE, songs / L1)
    shutil.copy(SAMPLE, songs / SONG)
    assert client.post("/touch/api/admin/first_pin", json={"pin": "1234"}).status_code == 200
    _select(client, state, "Dani")
    html = client.get("/touch/practica?song=" + quote(L1, safe="")).get_data(as_text=True)
    assert '"lesson": true' in html and '"lessonHands": 1' in html
    html = client.get("/touch/practica?song=" + quote(SONG, safe="")).get_data(as_text=True)
    assert '"lesson": false' in html


def test_practice_summary_posts_lesson_only_when_passed():
    """String level: finished() posts /touch/api/me/lesson behind lessonPassed() (curso,
    mode 0, >= 2 stars); the helper itself is unit-tested in tests/js/practice.test.mjs."""
    js = _read("practice.js")
    body = js[js.index("finished: function"):js.index("stop: function")]
    call = body[body.index("lessonPassed("):body.index('"/touch/api/me/lesson"')]
    for part in ("lesson: config.lesson", "lessonHands: config.lessonHands", "practice: st.practice",
                 "hands: st.hands", "start: this.startPoint", "end: this.endPoint", "stars: this.sumStars"):
        assert part in call, part
