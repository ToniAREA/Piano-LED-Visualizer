"""Touch practice screen (/touch/practica): routing, escaping and what its script sends."""
import os
import re
import shutil
from urllib.parse import quote

import pytest

from touch_harness import ROOT, make_client

STATIC = os.path.join(ROOT, "webinterface", "static", "touch")
SAMPLE = os.path.join(ROOT, "Songs", "Right_Here_Waiting.mid")


def _read(name):
    with open(os.path.join(STATIC, name), encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def env(tmp_path):
    from webinterface import webinterface
    client, state = make_client(str(tmp_path))
    songs = tmp_path / "Songs"
    songs.mkdir()
    webinterface.config["PLV_SONGS_DIR"] = str(songs)
    yield client, state, songs
    webinterface.config.pop("PLV_SONGS_DIR", None)


def _pin(client):
    assert client.post("/touch/api/admin/first_pin", json={"pin": "1234"}).status_code == 200


def _select(client, state, name="Dani"):
    pid = state.profile_manager.create_profile(name)
    assert client.post("/touch/api/select", json={"profile_id": pid}).status_code == 200
    return pid


def _url(song):
    return "/touch/practica?song=" + quote(song, safe="")


def test_practice_page_requires_profile(env):
    client, state, songs = env
    shutil.copy(SAMPLE, songs / "a.mid")
    r = client.get(_url("a.mid"))
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/primer-pin")
    _pin(client)
    r = client.get(_url("a.mid"))
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch")


def test_practice_page_unicode(env):
    client, state, songs = env
    name = "Für Élise.mid"
    shutil.copy(SAMPLE, songs / name)
    _pin(client)
    pid = _select(client, state)
    state.profile_manager.set_prefs(pid, theme="bosque")
    r = client.get(_url(name))
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert '<html lang="es" data-theme="bosque">' in html
    assert "Für Élise" in html  # default title, from the file name
    assert "touch/practice.js" in html and "touch/staff.js" in html and "practicePage(" in html
    # The file name reaches the script as JSON (tojson escapes it), never as markup.
    assert '"song": "F\\u00fcr \\u00c9lise.mid"' in html or '"song": "Für Élise.mid"' in html


def test_practice_page_uses_catalog_metadata_escaped(env):
    import json
    client, state, songs = env
    shutil.copy(SAMPLE, songs / "a.mid")
    hostile = "<img src=x onerror=alert(1)>"
    (songs / "catalog.json").write_text(json.dumps({"version": 1, "songs": [
        {"file": "a.mid", "title": hostile, "composer": "Ana </script>", "level": 2}]}), encoding="utf-8")
    _pin(client)
    _select(client, state)
    html = client.get(_url("a.mid")).get_data(as_text=True)
    assert hostile not in html and "onerror=alert" not in html.replace("onerror=alert(1)&gt;", "")
    assert "&lt;img src=x onerror=alert(1)&gt;" in html
    assert "Ana </script>" not in html
    assert "x-html" not in html


def test_practice_page_rejects_bad_song(env):
    client, state, songs = env
    shutil.copy(SAMPLE, songs / "a.mid")
    (songs.parent / "x.mid").write_bytes(b"MThd")
    _pin(client)
    _select(client, state)
    for bad in ("../x.mid", "../x", "/etc/passwd", "", "missing.mid", "a.txt"):
        r = client.get(_url(bad))
        assert r.status_code == 302 and r.headers["Location"].endswith("/touch/canciones"), bad
    r = client.get("/touch/practica")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/canciones")
    # The catalog page that follows shows the notice once.
    html = client.get("/touch/canciones").get_data(as_text=True)
    assert 'data-toast="No encuentro esa canción"' in html
    html = client.get("/touch/canciones").get_data(as_text=True)
    assert 'data-toast=""' in html


def test_practice_page_links(env):
    client, state, songs = env
    shutil.copy(SAMPLE, songs / "a.mid")
    _pin(client)
    _select(client, state)
    html = client.get(_url("a.mid")).get_data(as_text=True)
    # Plain navigations, so the catalog sees the practice page in document.referrer.
    assert re.search(r'<a [^>]*href="/touch/canciones"', html)
    assert re.search(r'<a [^>]*href="/touch"', html)
    assert "EMPEZAR" in html and "Preparando la canción…" in html
    assert "No se pudo cargar la canción" in html
    # Place reserved for the live staff (Task 6): a fixed clef panel and a scrolling view.
    assert 'x-ref="clefs"' in html and 'x-ref="staffView"' in html


def test_practice_page_has_stop_on_leave(env):
    js = _read("practice.js")
    # The pagehide listener itself stops the song...
    assert re.search(r'addEventListener\("pagehide",[^\n]*stopIfRunning\(\)', js)
    # ...which sends stop_learning_song in a request that survives the page going away.
    stop = js[js.index("stopIfRunning: function"):]
    stop = stop[:stop.index("\n      },")]
    assert "stop_learning_song" in stop and re.search(r"keepalive\s*:\s*true", stop)
    # Both header links stop it too, before the normal navigation.
    client, state, songs = env
    shutil.copy(SAMPLE, songs / "a.mid")
    _pin(client)
    _select(client, state)
    html = client.get(_url("a.mid")).get_data(as_text=True)
    for href in ("/touch/canciones", "/touch"):
        assert re.search(r'<a [^>]*href="%s"[^>]*@click="stopIfRunning\(\)"' % re.escape(href), html), href


def test_practice_start_waits_for_idle_engine():
    js = _read("practice.js")
    start = js[js.index("start: function"):js.index("startPlaying: function")]
    assert "busy" in start  # checks the engine thread before start_learning_song
    assert "Parando…" in open(os.path.join(ROOT, "webinterface", "templates", "touch", "practice.html"),
                              encoding="utf-8").read()
    load = js[js.index("load: function"):js.index("pollLoading: function")]
    assert load.index('"stop_learning_song"') < load.index('"learning_load_song"')


def test_practice_uses_only_open_settings():
    from webinterface.admin_guard import OPEN_SETTINGS
    js = _read("practice.js")
    names = set(re.findall(r"""\b(?:setting|settingUrl)\(\s*["']([a-z_]+)["']""", js))
    # change(field, value, "setting_name"[, sent]): the optimistic helper.
    names |= set(re.findall(r"""\bchange\(\s*["'][A-Za-z]+["']\s*,[^,]+,\s*["']([a-z_]+)["']""", js))
    names |= set(re.findall(r"setting_name=([a-z_]+)", js))
    assert {"learning_load_song", "start_learning_song", "stop_learning_song", "change_hands",
            "change_practice", "change_tempo", "learning_start_point", "learning_end_point",
            "change_learning_loop", "change_wrong_notes", "change_future_notes"} <= names
    assert names <= OPEN_SETTINGS, names - OPEN_SETTINGS


def test_practice_js_never_writes_html():
    js = _read("practice.js")
    assert not re.search(r"\.(innerHTML|outerHTML|insertAdjacentHTML)|x-html", js)


def test_practice_clears_engine_after_natural_end():
    """learn_midi ends with is_started_midi still True: the summary and every start clear it."""
    js = _read("practice.js")
    finished = js[js.index("finished: function"):js.index("stop: function")]
    assert finished.index('"stop_learning_song"') < finished.index("waitIdle(")
    start = js[js.index("start: function"):js.index("startPlaying: function")]
    assert start.index('"stop_learning_song"') < start.index('"start_learning_song"')
    poll = js[js.index("pollPlaying: function"):js.index("finished: function")]
    assert "!seenRunning" in poll and "NO_START_MS" in poll and "self.stop()" in poll


def test_practice_page_copy(env):
    client, state, songs = env
    shutil.copy(SAMPLE, songs / "a.mid")
    _pin(client)
    _select(client, state)
    html = client.get(_url("a.mid")).get_data(as_text=True)
    assert "Más opciones" not in html and re.search(r'class="btn more-btn"[^>]*>.*Ayudas</button>', html)
    assert 'x-text="sumDetailText()"' in html
    err = html[html.index('class="prac-error"'):]
    err = err[:err.index("</section>")]
    assert "Volver" not in err and "Canciones</a>" in err
    assert 'invalid_song: "Esa canción no se puede usar"' in _read("touch.js")


def test_practice_page_creates_engine_cache_dir(env):
    # Without Songs/cache/ the engine cannot load any song ("No se pudo cargar la canción").
    client, state, songs = env
    shutil.copy(SAMPLE, songs / "a.mid")
    _pin(client)
    _select(client, state)
    assert not (songs / "cache").exists()
    assert client.get(_url("a.mid")).status_code == 200
    assert (songs / "cache").is_dir()


def test_practice_seg_style_not_overridden():
    # The lights page once reused the ".seg" class with a two-column rule, which broke the
    # practice hand/mode selectors and pushed EMPEZAR off the 800x480 screen.
    css = _read("touch.css")
    assert len(re.findall(r"^\.seg\s*\{", css, re.M)) == 1
    assert "repeat(3, minmax(0, 1fr))" in css.split(".seg {", 1)[1].split("}", 1)[0]


def test_the_playing_view_moves_and_marks():
    path = os.path.join(os.path.dirname(__file__), "..", "webinterface/templates/touch/practice.html")
    with open(path, encoding="utf-8") as f:
        html = f.read()
    for mark in ("start", "end", "clear"):
        assert "flag('%s')" % mark in html
    assert "drag('down', $event, true)" in html and 'x-ref="band"' in html
    assert "markStart" not in html and "hasPlayed" not in html
