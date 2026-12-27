"""Song catalog: Songs/catalog.json merged with the real .mid files, its API and page."""
import json
import logging
import os
import re

import pytest

from touch_harness import ROOT, make_client
from lib.song_catalog import GENRES, load_catalog  # noqa: E402

FIELDS = {"file", "title", "composer", "genre", "level", "hands", "duration", "section",
          "lesson", "source", "license"}


def _songs(tmp_path, names, catalog=None, raw=None):
    songs = tmp_path / "Songs"
    songs.mkdir(exist_ok=True)
    for name in names:
        (songs / name).write_bytes(b"MThd")
    if raw is not None:
        (songs / "catalog.json").write_text(raw, encoding="utf-8")
    elif catalog is not None:
        (songs / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
    return str(songs)


def _by_file(entries):
    return {e["file"]: e for e in entries}


def test_catalog_without_file_lists_mids(tmp_path):
    root = _songs(tmp_path, ["Right_Here_Waiting.mid", "La Campanella.MID", "notes.txt",
                             "Everything_I_do_#2.mid"])
    os.mkdir(os.path.join(root, "cache"))
    entries = load_catalog(root)
    assert sorted(e["file"] for e in entries) == ["La Campanella.MID", "Right_Here_Waiting.mid"]
    song = _by_file(entries)["Right_Here_Waiting.mid"]
    assert set(song) == FIELDS
    assert song["title"] == "Right Here Waiting"
    assert song["genre"] == "Sin clasificar" and song["section"] == "repertorio"
    for key in ("composer", "level", "hands", "duration", "lesson", "source", "license"):
        assert song[key] is None, key


def test_catalog_missing_dir_is_empty(tmp_path):
    assert load_catalog(str(tmp_path / "nope")) == []


def test_catalog_merges_metadata(tmp_path):
    root = _songs(tmp_path, ["fur_elise.mid", "leccion1.mid"], catalog={"version": 1, "songs": [
        {"file": "fur_elise.mid", "title": "Für Elise", "composer": "Beethoven", "genre": "Clásica",
         "level": 3, "hands": 2, "duration": 175, "source": "Mutopia", "license": "CC0"},
        {"file": "leccion1.mid", "title": "Posición de Do", "genre": "Tradicional e infantil",
         "level": 1, "hands": 1, "section": "curso", "lesson": 1},
    ]})
    songs = _by_file(load_catalog(root))
    assert songs["fur_elise.mid"] == {
        "file": "fur_elise.mid", "title": "Für Elise", "composer": "Beethoven", "genre": "Clásica",
        "level": 3, "hands": 2, "duration": 175, "section": "repertorio", "lesson": None,
        "source": "Mutopia", "license": "CC0"}
    assert songs["leccion1.mid"]["section"] == "curso" and songs["leccion1.mid"]["lesson"] == 1


def test_songs_skips_missing_catalog_files(tmp_path):
    root = _songs(tmp_path, ["a.mid"], catalog={"version": 1, "songs": [
        {"file": "borrada.mid", "title": "Ya no está"},
        {"file": "../fuera.mid", "title": "Fuera"},
        {"file": "a.mid", "title": "A"},
    ]})
    assert [(e["file"], e["title"]) for e in load_catalog(root)] == [("a.mid", "A")]


def test_catalog_invalid_values_become_none(tmp_path, caplog):
    root = _songs(tmp_path, ["x.mid"], catalog={"version": 1, "songs": [
        {"file": "x.mid", "title": "  ", "composer": 7, "genre": "Rock", "level": 9, "hands": 3,
         "duration": -4, "section": "otra", "lesson": "uno", "source": ["a"], "license": True},
    ]})
    caplog.set_level(logging.WARNING)
    song = load_catalog(root)[0]
    assert song["title"] == "x"
    assert song["genre"] == "Sin clasificar" and song["section"] == "repertorio"
    for key in ("composer", "level", "hands", "duration", "lesson", "source", "license"):
        assert song[key] is None, key
    assert "level" in caplog.text and "catalog.json" in caplog.text


def test_catalog_rejects_bool_numbers(tmp_path):
    root = _songs(tmp_path, ["x.mid"], catalog={"version": 1, "songs": [
        {"file": "x.mid", "level": True, "hands": True, "lesson": False}]})
    song = load_catalog(root)[0]
    assert song["level"] is None and song["hands"] is None and song["lesson"] is None


@pytest.mark.parametrize("raw", ["{not json", "[1, 2]", '{"version": 1, "songs": {"a": 1}}',
                                 '{"version": 1, "songs": [1, {"title": "sin file"}]}'])
def test_catalog_broken_json_falls_back(tmp_path, caplog, raw):
    root = _songs(tmp_path, ["Mi_cancion.mid"], raw=raw)
    caplog.set_level(logging.WARNING)
    entries = load_catalog(root)
    assert [(e["file"], e["title"], e["genre"]) for e in entries] == [
        ("Mi_cancion.mid", "Mi cancion", "Sin clasificar")]
    assert "catalog.json" in caplog.text


def test_catalog_order_section_lesson_level_title(tmp_path):
    root = _songs(tmp_path, ["b.mid", "a.mid", "z.mid", "l2.mid", "l1.mid", "n.mid"], catalog={
        "version": 1, "songs": [
            {"file": "l2.mid", "section": "curso", "lesson": 2, "title": "Uno"},
            {"file": "l1.mid", "section": "curso", "lesson": 1, "title": "Dos"},
            {"file": "z.mid", "level": 1, "title": "Zeta"},
            {"file": "b.mid", "level": 2, "title": "Beta"},
            {"file": "a.mid", "level": 2, "title": "Álamo"},
            {"file": "n.mid", "title": "Nivel desconocido"},
        ]})
    assert [e["file"] for e in load_catalog(root)] == ["l1.mid", "l2.mid", "z.mid", "a.mid", "b.mid", "n.mid"]


def test_catalog_genres_constant():
    assert GENRES == ("Tradicional e infantil", "Clásica", "Navidad", "Misterio",
                      "Dibujos y películas", "Actualidad y pop", "Sin clasificar")


# ------------------------------------------------------------------ routes
@pytest.fixture
def env(tmp_path):
    from webinterface import webinterface
    client, state = make_client(str(tmp_path))
    webinterface.config["PLV_SONGS_DIR"] = str(tmp_path / "Songs")
    yield client, state, tmp_path
    webinterface.config.pop("PLV_SONGS_DIR", None)


def _pin(client):
    assert client.post("/touch/api/admin/first_pin", json={"pin": "1234"}).status_code == 200


def _select(client, state, name="Dani"):
    pid = state.profile_manager.create_profile(name)
    assert client.post("/touch/api/select", json={"profile_id": pid}).status_code == 200
    return pid


def test_songs_route_needs_profile(env):
    client, _, tmp_path = env
    _songs(tmp_path, ["a.mid"])
    r = client.get("/touch/api/songs")
    assert r.status_code == 400 and r.get_json()["error"] == "no_profile"


def test_songs_route_marks_favorites_and_best(env):
    client, state, tmp_path = env
    _songs(tmp_path, ["Für Elise.mid", "b.mid", "c.mid"], catalog={"version": 1, "songs": [
        {"file": "b.mid", "title": "Be", "level": 1}]})
    pid = _select(client, state)
    pm = state.profile_manager
    pm.set_favorite(pid, "Für Elise.mid", True)
    pm.update_highscore(pid, "Für Elise.mid", 820)
    pm.update_highscore(pid, "b.mid", 15)
    other = pm.create_profile("Toni")
    pm.set_favorite(other, "c.mid", True)
    pm.update_highscore(other, "c.mid", 999)
    r = client.get("/touch/api/songs")
    assert r.status_code == 200
    body = r.get_json()
    assert body["success"] is True
    songs = {s["file"]: s for s in body["songs"]}
    assert [s["file"] for s in body["songs"]] == ["b.mid", "c.mid", "Für Elise.mid"]
    assert songs["Für Elise.mid"]["favorite"] is True and songs["Für Elise.mid"]["best"] == 820
    assert songs["b.mid"]["favorite"] is False and songs["b.mid"]["best"] == 15
    assert songs["c.mid"]["favorite"] is False and songs["c.mid"]["best"] is None
    assert set(songs["b.mid"]) == FIELDS | {"favorite", "best", "lesson_stars", "added"}


def test_songs_route_is_open_without_admin(env):
    from webinterface.admin_guard import is_request_allowed
    assert is_request_allowed("GET", "/touch/api/songs", {})


def test_catalog_page_needs_profile(env):
    client, state, _ = env
    assert client.get("/touch/canciones").headers["Location"].endswith("/touch/primer-pin")
    _pin(client)
    r = client.get("/touch/canciones")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch")


def test_catalog_page_renders_for_profile(env):
    client, state, _ = env
    _pin(client)
    pid = _select(client, state, "Dani")
    state.profile_manager.set_prefs(pid, theme="caramelo", avatar="gato-piano")
    r = client.get("/touch/canciones")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert '<html lang="es" data-theme="caramelo">' in html
    assert "Canciones de Dani" in html and "touch/avatars/gato-piano.svg" in html
    assert 'href="/touch/perfil"' in html and 'href="/touch"' in html
    assert "touch/catalog.js" in html and "catalogPage(" in html


def test_select_redirect_target_is_catalog():
    with open(os.path.join(ROOT, "webinterface", "static", "touch", "touch.js"), encoding="utf-8") as f:
        js = f.read()
    picker = js[js.index("function pickerPage"):js.index("function profilePage")]
    assert '"/touch/canciones"' in picker and "/touch/perfil" not in picker


def test_catalog_page_escapes_titles(env):
    client, state, tmp_path = env
    hostile = "<img src=x onerror=alert(1)>"
    _songs(tmp_path, ["a.mid"], catalog={"version": 1, "songs": [
        {"file": "a.mid", "title": hostile, "composer": hostile}]})
    _pin(client)
    _select(client, state, "<b>Ana</b>")
    html = client.get("/touch/canciones").get_data(as_text=True)
    assert hostile not in html and "onerror" not in html
    assert "<b>Ana</b>" not in html and "&lt;b&gt;Ana&lt;/b&gt;" in html
    # Song text is only ever bound with x-text, never x-html / innerHTML.
    assert "x-html" not in html
    with open(os.path.join(ROOT, "webinterface", "static", "touch", "catalog.js"), encoding="utf-8") as f:
        assert not re.search(r"\.(innerHTML|outerHTML|insertAdjacentHTML)|x-html", f.read())
    assert re.search(r'x-text="s\.title"', html)
    assert client.get("/touch/api/songs").get_json()["songs"][0]["title"] == hostile


def test_profile_page_links_back_to_catalog(env):
    client, state, _ = env
    _pin(client)
    _select(client, state)
    html = client.get("/touch/perfil").get_data(as_text=True)
    assert 'href="/touch/canciones"' in html


def test_catalog_too_big_falls_back(tmp_path, caplog, monkeypatch):
    import lib.song_catalog as sc
    root = _songs(tmp_path, ["a_b.mid"], catalog={"version": 1, "songs": [
        {"file": "a_b.mid", "title": "Con ficha", "level": 2}]})
    monkeypatch.setattr(sc, "MAX_CATALOG_BYTES", 10)
    caplog.set_level(logging.WARNING)
    assert [(e["title"], e["level"]) for e in load_catalog(root)] == [("a b", None)]
    assert "catalog.json" in caplog.text and "limit" in caplog.text


def test_catalog_size_limit_is_2mb():
    import lib.song_catalog as sc
    assert sc.MAX_CATALOG_BYTES == 2 * 1024 * 1024


def test_catalog_js_keeps_scroll_out_of_alpine_data():
    with open(os.path.join(ROOT, "webinterface", "static", "touch", "catalog.js"), encoding="utf-8") as f:
        js = f.read()
    handler = js[js.index("rememberScroll: function"):js.index("changed: function")]
    # Only closure variables are written on scroll; any `this.x =` / `self.x =` would
    # make Alpine 2 re-render every card on every scroll event.
    assert not re.search(r"\b(this|self)\.\w+\s*=[^=]", handler)
    assert "get visible" not in js  # computed once per state change, not per render
