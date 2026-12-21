"""Songs admin (upload / delete / catalog edit) and song-path hardening of the original API."""
import json
import os
import threading
import types

import pytest

from touch_harness import make_client

MIDI = b"MThd\x00\x00\x00\x06\x00\x00\x00\x01\x01\xe0MTrk\x00\x00\x00\x04\x00\xff\x2f\x00"


@pytest.fixture
def env(tmp_path):
    from webinterface import webinterface
    client, st = make_client(str(tmp_path))
    st.songs = tmp_path / "Songs"
    (st.songs / "cache").mkdir(parents=True, exist_ok=True)
    st.outside = tmp_path / "outside"
    st.outside.mkdir()
    webinterface.config["PLV_SONGS_DIR"] = str(st.songs)
    yield client, st
    webinterface.config.pop("PLV_SONGS_DIR", None)


def _login(client, st, pin="1234"):
    st.admin_auth.set_pin(pin)
    with client.session_transaction() as s:
        assert st.admin_auth.login(s, pin)


def _song(st, name, data=MIDI):
    (st.songs / name).write_bytes(data)


def _catalog(st):
    return json.loads((st.songs / "catalog.json").read_text(encoding="utf-8"))


# --- lib/song_admin ---------------------------------------------------------------
@pytest.mark.parametrize("name", ["../x.mid", "/etc/passwd", "a/b.mid", ".hidden.mid", "x\x00.mid",
                                  "a\\b.mid", "", "..", "out.mid"])
def test_safe_path_rejects(env, name):
    from lib.song_admin import SongAdminError, safe_song_path
    _, st = env
    (st.outside / "target.mid").write_bytes(MIDI)
    os.symlink(st.outside / "target.mid", st.songs / "out.mid")
    with pytest.raises(SongAdminError) as e:
        safe_song_path(str(st.songs), name)
    assert e.value.code == "invalid_song"


def test_safe_path_accepts_plain_name(env):
    from lib.song_admin import safe_song_path
    _, st = env
    _song(st, "Para Elisa.mid")
    assert safe_song_path(str(st.songs), "Para Elisa.mid") == os.path.realpath(st.songs / "Para Elisa.mid")
    assert safe_song_path(str(st.songs), "nueva.MID") == os.path.join(os.path.realpath(st.songs), "nueva.MID")


def test_upload_ok_and_exists(env):
    from lib.song_admin import SongAdminError, save_upload
    _, st = env
    assert save_upload(str(st.songs), "nueva.mid", MIDI) == "nueva.mid"
    assert (st.songs / "nueva.mid").read_bytes() == MIDI
    with pytest.raises(SongAdminError) as e:
        save_upload(str(st.songs), "nueva.mid", MIDI + b"x")
    assert e.value.code == "exists"
    assert (st.songs / "nueva.mid").read_bytes() == MIDI
    assert not [n for n in os.listdir(st.songs) if n.endswith(".tmp")]


def test_upload_route_ok_exists_and_invalid(env):
    import io
    client, st = env
    _login(client, st)
    r = client.post("/touch/api/admin/songs/upload",
                    data={"file": (io.BytesIO(MIDI), "Mi canción.mid")}, content_type="multipart/form-data")
    assert r.status_code == 200 and r.get_json() == {"success": True, "song": "Mi canción.mid"}
    assert (st.songs / "Mi canción.mid").read_bytes() == MIDI
    r = client.post("/touch/api/admin/songs/upload",
                    data={"file": (io.BytesIO(b"MThd other"), "Mi canción.mid")},
                    content_type="multipart/form-data")
    assert r.status_code == 409 and r.get_json()["error"] == "exists"
    assert (st.songs / "Mi canción.mid").read_bytes() == MIDI
    r = client.post("/touch/api/admin/songs/upload",
                    data={"file": (io.BytesIO(MIDI), "../fuera.mid")}, content_type="multipart/form-data")
    assert r.status_code == 400 and r.get_json()["error"] == "invalid_song"
    assert not (st.songs.parent / "fuera.mid").exists()
    r = client.post("/touch/api/admin/songs/upload", data={}, content_type="multipart/form-data")
    assert r.status_code == 400 and r.get_json()["error"] == "bad_request"


def test_upload_not_midi(env):
    import io
    from lib.song_admin import SongAdminError, save_upload
    client, st = env
    for name, data in (("a.mid", b"RIFF1234"), ("b.mp3", MIDI)):
        with pytest.raises(SongAdminError) as e:
            save_upload(str(st.songs), name, data)
        assert e.value.code == "not_midi"
    _login(client, st)
    r = client.post("/touch/api/admin/songs/upload",
                    data={"file": (io.BytesIO(b"hello"), "c.mid")}, content_type="multipart/form-data")
    assert r.status_code == 400 and r.get_json()["error"] == "not_midi"
    assert sorted(os.listdir(st.songs)) == ["cache"]


def test_upload_too_large(env):
    import io
    from lib.song_admin import MAX_UPLOAD_BYTES, SongAdminError, save_upload
    client, st = env
    assert MAX_UPLOAD_BYTES == 5 * 1024 * 1024
    big = MIDI + b"\0" * MAX_UPLOAD_BYTES
    with pytest.raises(SongAdminError) as e:
        save_upload(str(st.songs), "big.mid", big)
    assert e.value.code == "too_large"
    _login(client, st)
    r = client.post("/touch/api/admin/songs/upload",
                    data={"file": (io.BytesIO(big), "big.mid")}, content_type="multipart/form-data")
    assert r.status_code == 400 and r.get_json()["error"] == "too_large"
    assert not (st.songs / "big.mid").exists()


def test_delete_removes_siblings_cache_entry_and_db_rows(env):
    client, st = env
    _login(client, st)
    pm = st.profile_manager
    _song(st, "a.mid"); _song(st, "b.mid")
    for ext in (".abc", ".musicxml"):
        (st.songs / ("a" + ext)).write_text("x")
    (st.songs / "cache" / "a.mid.p").write_bytes(b"p")
    (st.songs / "catalog.json").write_text(json.dumps({"version": 1, "songs": [
        {"file": "a.mid", "title": "A"}, {"file": "b.mid", "title": "B"}]}), encoding="utf-8")
    pid = pm.create_profile("Ana")
    pm.ensure_song_entries(pid)
    pm.update_highscore(pid, "a.mid", 50)
    pm.set_favorite(pid, "a.mid", True)
    pm.set_favorite(pid, "b.mid", True)
    st.learning.is_loaded_midi = {"a.mid": True}

    r = client.post("/touch/api/admin/songs/delete", json={"song": "a.mid"})
    assert r.status_code == 200 and r.get_json() == {"success": True}
    assert sorted(os.listdir(st.songs)) == ["b.mid", "cache", "catalog.json"]
    assert os.listdir(st.songs / "cache") == []
    assert [s["file"] for s in _catalog(st)["songs"]] == ["b.mid"]
    assert "a.mid" not in pm.get_highscores(pid) and "b.mid" in pm.get_highscores(pid)
    assert pm.get_favorites(pid) == ["b.mid"]
    with pm._connect() as conn:
        names = [r[0] for r in conn.execute("SELECT song_name FROM learning_settings")]
    assert names == ["b.mid"]
    assert st.learning.is_loaded_midi == {}

    r = client.post("/touch/api/admin/songs/delete", json={"song": "a.mid"})
    assert r.status_code == 404 and r.get_json()["error"] == "not_found"
    for bad in ("../b.mid", "catalog.json", "cache"):
        r = client.post("/touch/api/admin/songs/delete", json={"song": bad})
        assert r.status_code == 400 and r.get_json()["error"] == "invalid_song"
    assert (st.songs / "catalog.json").exists()


def test_delete_symlink_out_refused(env):
    client, st = env
    _login(client, st)
    (st.outside / "keep.mid").write_bytes(MIDI)
    os.symlink(st.outside / "keep.mid", st.songs / "link.mid")
    r = client.post("/touch/api/admin/songs/delete", json={"song": "link.mid"})
    assert r.status_code == 400 and r.get_json()["error"] == "invalid_song"
    assert (st.outside / "keep.mid").exists()


def test_delete_in_use_refused(env):
    client, st = env
    _login(client, st)
    _song(st, "a.mid"); _song(st, "b.mid")
    stop = threading.Event()
    worker = threading.Thread(target=stop.wait)
    worker.start()
    try:
        st.learning.current_song_name = "a.mid"
        st.learning.t = worker
        r = client.post("/touch/api/admin/songs/delete", json={"song": "a.mid"})
        assert r.status_code == 409 and r.get_json()["error"] == "song_in_use"
        assert (st.songs / "a.mid").exists()
        # Another song may go while the engine is busy.
        assert client.post("/touch/api/admin/songs/delete", json={"song": "b.mid"}).status_code == 200
    finally:
        stop.set()
        worker.join()
    # Idle engine: the loaded song can be deleted.
    assert client.post("/touch/api/admin/songs/delete", json={"song": "a.mid"}).status_code == 200


def test_update_entry_validates_and_writes_atomically(env):
    from lib.song_admin import SongAdminError, update_entry
    from lib.song_catalog import load_catalog
    client, st = env
    _song(st, "a.mid")
    root = str(st.songs)
    for fields in ({"genre": "Rock"}, {"title": ""}, {"title": "x" * 201}, {"level": 6},
                   {"level": True}, {"hands": 3}, {"section": "otro"}, {"lesson": 0},
                   {"composer": "c" * 201}, {"duration": 10}, {"file": "b.mid"}):
        with pytest.raises(SongAdminError) as e:
            update_entry(root, "a.mid", fields)
        assert e.value.code == "invalid_field", fields
    assert not (st.songs / "catalog.json").exists()

    song = update_entry(root, "a.mid", {"title": " Para Elisa ", "composer": "Beethoven",
                                         "genre": "Clásica", "level": 2, "hands": 2,
                                         "section": "curso", "lesson": 3})
    expected = {"file": "a.mid", "title": "Para Elisa", "composer": "Beethoven", "genre": "Clásica",
                "level": 2, "hands": 2, "duration": None, "section": "curso", "lesson": 3,
                "source": None, "license": None}
    assert song == expected
    assert load_catalog(root) == [expected]
    data = _catalog(st)
    assert data["version"] == 1 and data["songs"][0]["title"] == "Para Elisa"
    assert not [n for n in os.listdir(st.songs) if n.endswith(".tmp")]

    song = update_entry(root, "a.mid", {"composer": None, "level": None, "lesson": None})
    assert (song["composer"], song["level"], song["lesson"], song["title"]) == (None, None, None, "Para Elisa")

    with pytest.raises(SongAdminError) as e:
        update_entry(root, "nada.mid", {"title": "x"})
    assert e.value.code == "not_found"

    _login(client, st)
    r = client.post("/touch/api/admin/songs/update", json={"song": "a.mid", "fields": {"level": 4}})
    assert r.status_code == 200 and r.get_json()["song"]["level"] == 4
    r = client.post("/touch/api/admin/songs/update", json={"song": "a.mid", "fields": {"genre": "Rock"}})
    assert r.status_code == 400 and r.get_json()["error"] == "invalid_field"
    r = client.post("/touch/api/admin/songs/update", json={"song": "../a.mid", "fields": {"level": 1}})
    assert r.status_code == 400 and r.get_json()["error"] == "invalid_song"
    r = client.post("/touch/api/admin/songs/update", json={"song": "a.mid", "fields": []})
    assert r.status_code == 400 and r.get_json()["error"] == "bad_request"


def test_update_keeps_other_entries_and_unknown_keys(env):
    from lib.song_admin import update_entry
    _, st = env
    _song(st, "a.mid"); _song(st, "b.mid")
    (st.songs / "catalog.json").write_text(json.dumps({"version": 1, "songs": [
        {"file": "a.mid", "title": "A", "source": "IMSLP", "nota": "a mano"},
        {"file": "b.mid", "title": "B"}]}), encoding="utf-8")
    update_entry(str(st.songs), "a.mid", {"level": 1})
    songs = _catalog(st)["songs"]
    assert songs[0] == {"file": "a.mid", "title": "A", "source": "IMSLP", "nota": "a mano", "level": 1}
    assert songs[1] == {"file": "b.mid", "title": "B"}


def test_update_refuses_unreadable_catalog(env):
    from lib.song_admin import SongAdminError, update_entry
    _, st = env
    _song(st, "a.mid")
    (st.songs / "catalog.json").write_text("{ roto", encoding="utf-8")
    with pytest.raises(SongAdminError) as e:
        update_entry(str(st.songs), "a.mid", {"level": 1})
    assert e.value.code == "catalog_error"
    assert (st.songs / "catalog.json").read_text(encoding="utf-8") == "{ roto"


def test_routes_require_admin(env):
    client, st = env
    st.admin_auth.set_pin("1234")
    _song(st, "a.mid")
    for path, kw in (("/touch/api/admin/songs/upload", {"data": {}}),
                     ("/touch/api/admin/songs/delete", {"json": {"song": "a.mid"}}),
                     ("/touch/api/admin/songs/update", {"json": {"song": "a.mid", "fields": {"level": 1}}})):
        r = client.post(path, **kw)
        assert r.status_code in (401, 403), path
    assert (st.songs / "a.mid").exists()


def test_forget_song(env):
    _, st = env
    pm = st.profile_manager
    _song(st, "a.mid")
    pid = pm.create_profile("Ana")
    pm.ensure_song_entries(pid)
    pm.set_favorite(pid, "a.mid", True)
    (st.songs / "a.mid").unlink()  # get_highscores re-creates rows for files still present
    pm.forget_song("a.mid")
    assert pm.get_highscores(pid) == {} and pm.get_favorites(pid) == []


# --- original API hardening ---------------------------------------------------------
def _setting(client, name, value, second=None):
    q = {"setting_name": name, "value": value}
    if second is not None:
        q["second_value"] = second
    return client.get("/api/change_setting", query_string=q)


def test_old_remove_song_rejects_traversal(env):
    client, st = env
    _login(client, st)
    (st.outside / "victim.mid").write_bytes(MIDI)
    os.symlink(st.outside / "victim.mid", st.songs / "link.mid")
    for bad in ("../outside/victim.mid", str(st.outside / "victim.mid"), "link.mid",
                "../outside/victim_main.mid", "_main.mid"):
        r = _setting(client, "remove_song", bad)
        assert r.status_code == 400 and r.get_json() == {"success": False, "error": "invalid_song"}, bad
    assert (st.outside / "victim.mid").exists()


def test_old_remove_song_still_works(env):
    client, st = env
    _login(client, st)
    _song(st, "a.mid"); (st.songs / "a.abc").write_text("x"); (st.songs / "cache" / "a.mid.p").write_bytes(b"p")
    assert _setting(client, "remove_song", "a.mid").get_json()["success"] is True
    assert not (st.songs / "a.mid").exists() and not (st.songs / "a.abc").exists()
    assert not (st.songs / "cache" / "a.mid.p").exists()
    _song(st, "rec_main.mid"); _song(st, "rec_#1.mid"); _song(st, "otra.mid")
    assert _setting(client, "remove_song", "rec_main.mid").get_json()["success"] is True
    assert sorted(os.listdir(st.songs)) == ["cache", "otra.mid"]


def test_old_change_song_name_rejects_traversal(env):
    client, st = env
    _login(client, st)
    _song(st, "a.mid")
    (st.outside / "victim.mid").write_bytes(MIDI)
    for value, second in (("a.mid", "../outside/x.mid"), ("../outside/victim.mid", "b.mid"),
                          ("a.mid", "/tmp/x.mid"), ("a.mid", ".a.mid")):
        r = _setting(client, "change_song_name", value, second)
        assert r.status_code == 400 and r.get_json() == {"success": False, "error": "invalid_song"}
    assert (st.songs / "a.mid").exists() and (st.outside / "victim.mid").exists()
    assert not (st.outside / "x.mid").exists()


def test_old_change_song_name_still_works(env):
    client, st = env
    _login(client, st)
    _song(st, "a.mid"); (st.songs / "cache" / "a.mid.p").write_bytes(b"p")
    r = _setting(client, "change_song_name", "a.mid", "b.mid")
    assert r.get_json()["success"] is True
    assert (st.songs / "b.mid").exists() and (st.songs / "cache" / "b.mid.p").exists()
    _song(st, "c.mid")  # no cache file: still renamed
    assert _setting(client, "change_song_name", "c.mid", "d.mid").get_json()["success"] is True
    assert (st.songs / "d.mid").exists()
    r = _setting(client, "change_song_name", "d.mid", "b.mid")
    assert r.get_json()["success"] is False and (st.songs / "d.mid").exists()


def test_old_download_sheet_music_contained(env):
    client, st = env
    _song(st, "a.mid"); (st.songs / "a.abc").write_text("X:1")
    (st.outside / "s.abc").write_text("secret")
    r = _setting(client, "download_sheet_music", "a.mid")
    assert r.status_code == 200 and r.data == b"X:1"
    r.close()
    for bad in ("../outside/s.mid", str(st.outside / "s.mid")):
        r = _setting(client, "download_sheet_music", bad)
        assert r.status_code == 400 and r.get_json()["error"] == "invalid_song"
    os.symlink(st.outside / "s.abc", st.songs / "l.abc")
    _song(st, "l.mid")
    st.learning.convert_midi_to_abc = lambda name: None
    r = _setting(client, "download_sheet_music", "l.mid")
    assert r.status_code != 200 and b"secret" not in r.data


def test_learning_load_song_contained(env):
    client, st = env
    calls = []
    st.learning.load_midi = lambda name: calls.append(name)
    for bad in ("../outside/x.mid", "/etc/x.mid", "a/b.mid", "notes.txt"):
        r = _setting(client, "learning_load_song", bad)
        assert r.status_code == 400 and r.get_json() == {"success": False, "error": "invalid_song"}
    assert calls == []
    _song(st, "a.mid")
    r = _setting(client, "learning_load_song", "a.mid")
    assert r.status_code == 200 and r.get_json()["success"] is True
    st.learning.t.join()
    assert calls == ["a.mid"]


def test_start_midi_play_contained(env, monkeypatch):
    from webinterface import views_api
    client, st = env
    calls = []
    monkeypatch.setattr(views_api, "play_midi", lambda name, *a: calls.append(name))
    st.saving = types.SimpleNamespace(t=None)
    st.midiports = st.ledsettings = st.ledstrip = None
    for bad in ("../outside/x.mid", "/etc/x.mid", "..\\x.mid", ".x.mid"):
        r = _setting(client, "start_midi_play", bad)
        assert r.status_code == 400 and r.get_json() == {"success": False, "error": "invalid_song"}
    assert calls == [] and st.saving.t is None
    _song(st, "a.mid")
    r = _setting(client, "start_midi_play", "a.mid")
    assert r.status_code == 200
    st.saving.t.join()
    assert calls == ["a.mid"]


# --- fix round 1 ----------------------------------------------------------------------
def test_old_change_song_name_main_renames_only_group_mids(env):
    client, st = env
    _login(client, st)
    (st.songs / "catalog.json").write_text('{"version": 1, "songs": []}', encoding="utf-8")
    _song(st, "ca_main.mid"); _song(st, "ca_#1.mid"); _song(st, "cancion.mid")
    r = _setting(client, "change_song_name", "ca_main.mid", "zz.mid")
    assert r.get_json()["success"] is True
    assert sorted(os.listdir(st.songs)) == ["cache", "cancion.mid", "catalog.json", "zz_#1.mid", "zz_main.mid"]


def test_old_remove_song_main_matches_prefix_only(env):
    client, st = env
    _login(client, st)
    keep = "Toni y Dani - Himno a la alegría.mid"
    _song(st, "To_main.mid"); _song(st, "To_#1.mid"); _song(st, keep); (st.songs / "To_notas.txt").write_text("x")
    assert _setting(client, "remove_song", "To_main.mid").get_json()["success"] is True
    assert sorted(os.listdir(st.songs)) == sorted(["cache", keep, "To_notas.txt"])


def test_main_group_helper_used_by_download_song(env):
    from webinterface.views_api import _main_group
    _, st = env
    _song(st, "To_main.mid"); _song(st, "To_#1.MID"); _song(st, "Toni.mid"); (st.songs / "To_x.zip").write_bytes(b"z")
    assert _main_group(str(st.songs), "To_main.mid") == ("To", ["To_#1.MID", "To_main.mid"])


def test_old_change_song_name_missing_source_404(env):
    client, st = env
    _login(client, st)
    r = _setting(client, "change_song_name", "nada.mid", "otra.mid")
    assert r.status_code == 404 and r.get_json()["error"] == "not_found"


@pytest.mark.parametrize("name", ["a#b.mid", "a&b.mid", "50%.mid", "a+b.mid", "rec_#1.mid"])
def test_upload_rejects_url_unsafe_names(env, name):
    from lib.song_admin import SongAdminError, save_upload
    _, st = env
    with pytest.raises(SongAdminError) as e:
        save_upload(str(st.songs), name, MIDI)
    assert e.value.code == "bad_name"
    assert sorted(os.listdir(st.songs)) == ["cache"]


def test_upload_nfc_duplicates_and_mode(env):
    import stat
    import unicodedata
    from lib.song_admin import SongAdminError, save_upload
    _, st = env
    decomposed = unicodedata.normalize("NFD", "Canción.mid")
    stored = save_upload(str(st.songs), decomposed, MIDI)
    assert stored == "Canción.mid" == unicodedata.normalize("NFC", stored)
    assert stat.S_IMODE(os.stat(st.songs / stored).st_mode) == 0o644
    with pytest.raises(SongAdminError) as e:
        save_upload(str(st.songs), "CANCIÓN.mid", MIDI)
    assert e.value.code == "exists"


def test_catalog_written_0644(env):
    import stat
    from lib.song_admin import update_entry
    _, st = env
    _song(st, "a.mid")
    update_entry(str(st.songs), "a.mid", {"level": 1})
    assert stat.S_IMODE(os.stat(st.songs / "catalog.json").st_mode) == 0o644


def test_delete_inside_symlink_removes_link_only(env):
    client, st = env
    _login(client, st)
    _song(st, "a.mid"); _song(st, "b.mid")
    os.symlink(st.songs / "a.mid", st.songs / "link.mid")
    os.symlink(st.songs / "b.mid", st.songs / "link2.mid")
    assert client.post("/touch/api/admin/songs/delete", json={"song": "link.mid"}).status_code == 200
    assert _setting(client, "remove_song", "link2.mid").get_json()["success"] is True
    assert sorted(os.listdir(st.songs)) == ["a.mid", "b.mid", "cache"]


def test_delete_in_use_compares_real_paths(env):
    client, st = env
    _login(client, st)
    _song(st, "a.mid")
    os.symlink(st.songs / "a.mid", st.songs / "link.mid")
    stop = threading.Event()
    worker = threading.Thread(target=stop.wait)
    worker.start()
    try:
        st.learning.current_song_name = "link.mid"
        st.learning.t = worker
        r = client.post("/touch/api/admin/songs/delete", json={"song": "a.mid"})
        assert r.status_code == 409 and r.get_json()["error"] == "song_in_use"
    finally:
        stop.set()
        worker.join()


def test_delete_survives_catalog_write_failure(env, monkeypatch):
    from lib import song_admin
    client, st = env
    _login(client, st)
    pm = st.profile_manager
    _song(st, "a.mid")
    (st.songs / "catalog.json").write_text(json.dumps({"version": 1, "songs": [{"file": "a.mid"}]}),
                                           encoding="utf-8")
    pid = pm.create_profile("Ana")
    pm.set_favorite(pid, "a.mid", True)
    st.learning.is_loaded_midi = {"a.mid": True}

    def boom(root, data):
        raise OSError("disk full")
    monkeypatch.setattr(song_admin, "_write_raw", boom)
    r = client.post("/touch/api/admin/songs/delete", json={"song": "a.mid"})
    assert r.status_code == 200
    assert pm.get_favorites(pid) == [] and st.learning.is_loaded_midi == {}


# --- fix round 2 ----------------------------------------------------------------------
def test_is_main_group_decision():
    from webinterface.views_api import _is_main_group
    assert _is_main_group("rec_main.mid")
    for name in ("a_main_theme.mid", "x_maintenance.mid", "main.mid", "a_main.MID.bak", None):
        assert not _is_main_group(name), name


def test_old_remove_song_main_in_middle_is_single_file(env):
    client, st = env
    _login(client, st)
    _song(st, "a_main_theme.mid"); (st.songs / "a_main_theme.abc").write_text("x"); _song(st, "a_main_x.mid")
    r = _setting(client, "remove_song", "a_main_theme.mid")
    assert r.get_json()["success"] is True
    assert sorted(os.listdir(st.songs)) == ["a_main_x.mid", "cache"]


def test_old_change_song_name_main_in_middle_is_single_file(env):
    client, st = env
    _login(client, st)
    _song(st, "a_main_theme.mid"); _song(st, "x_maintenance.mid")
    assert _setting(client, "change_song_name", "a_main_theme.mid", "tema.mid").get_json()["success"] is True
    assert sorted(os.listdir(st.songs)) == ["cache", "tema.mid", "x_maintenance.mid"]


def test_old_main_group_missing_source_404(env):
    client, st = env
    _login(client, st)
    for setting, second in (("remove_song", None), ("change_song_name", "otra.mid")):
        r = _setting(client, setting, "nada_main.mid", second)
        assert r.status_code == 404 and r.get_json()["error"] == "not_found", setting


def test_download_song_branch_decision(env, monkeypatch, tmp_path):
    from webinterface import views_api
    client, st = env
    monkeypatch.chdir(tmp_path)
    sent = []

    def fake_send_file(path, **kw):
        sent.append((path.getvalue() if hasattr(path, "getvalue") else path, kw["download_name"]))
        return "ok"
    monkeypatch.setattr(views_api, "send_file", fake_send_file)
    _song(st, "a_main_theme.mid"); _song(st, "a_main_x.mid")
    assert _setting(client, "download_song", "a_main_theme.mid").status_code == 200
    assert sent[-1][1] == "a_main_theme.mid"
    assert not [n for n in os.listdir(st.songs) if n.endswith(".zip")]
    _song(st, "rec_main.mid"); _song(st, "rec_#1.mid")
    assert _setting(client, "download_song", "rec_main.mid").status_code == 200
    assert sent[-1][1] == "rec_main.zip"
    import io
    import zipfile
    assert not [n for n in os.listdir(st.songs) if n.endswith(".zip")]  # built in memory
    with zipfile.ZipFile(io.BytesIO(sent[-1][0])) as z:
        assert sorted(z.namelist()) == ["Songs/rec_#1.mid", "Songs/rec_main.mid"]
    r = _setting(client, "download_song", "nada_main.mid")
    assert r.status_code == 404 and r.get_json()["error"] == "not_found"


def test_nfc_fold_is_stable():
    import unicodedata
    from lib.song_admin import _nfc_fold
    for text in ("Canción", unicodedata.normalize("NFD", "CANCIÓN"), "Straße", "ǰ"):
        once = _nfc_fold(text)
        assert once == unicodedata.normalize("NFC", once) and _nfc_fold(once) == once
