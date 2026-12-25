"""Touch-screen pages: routing, escaping, themes and avatars."""
import os
import re
import subprocess
import sys

import pytest

from touch_harness import ROOT, make_client

STATIC = os.path.join(ROOT, "webinterface", "static", "touch")
THEME_VARS = ("--bg", "--surface", "--text", "--text-muted", "--accent", "--on-accent")


@pytest.fixture
def env(tmp_path):
    return make_client(str(tmp_path))


def _with_pin(client, pin="1234"):
    assert client.post("/touch/api/admin/first_pin", json={"pin": pin}).status_code == 200


def _theme_blocks():
    with open(os.path.join(STATIC, "themes.css"), encoding="utf-8") as f:
        css = f.read()
    blocks = {}
    for theme_id, body in re.findall(r'\[data-theme="([a-z]+)"\]\s*\{([^}]*)\}', css):
        blocks[theme_id] = dict(re.findall(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", body))
    return blocks


def _luminance(hex_color):
    def channel(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def _contrast(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_touch_redirects_to_first_pin_when_unset(env):
    client, _ = env
    r = client.get("/touch")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/primer-pin")
    for path in ("/touch/perfil", "/touch/canciones", "/touch/admin/usuarios"):
        assert client.get(path).headers["Location"].endswith("/touch/primer-pin")
    assert client.get("/touch/primer-pin").status_code == 200


def test_first_pin_page_redirects_once_pin_is_set(env):
    client, _ = env
    _with_pin(client)
    r = client.get("/touch/primer-pin")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch")


def test_picker_lists_profiles_escaped(env):
    client, state = env
    _with_pin(client)
    state.profile_manager.create_profile("<b>x</b>")
    state.profile_manager.create_profile("Dani")
    html = client.get("/touch").get_data(as_text=True)
    assert "&lt;b&gt;x&lt;/b&gt;" in html and "<b>x</b>" not in html
    assert "Dani" in html and 'data-theme="noche"' in html
    assert "¿Quién va a tocar?" in html


def test_profile_page_needs_selection_and_uses_profile_theme(env):
    client, state = env
    _with_pin(client)
    assert client.get("/touch/perfil").headers["Location"].endswith("/touch")
    pid = state.profile_manager.create_profile("Dani")
    state.profile_manager.set_prefs(pid, theme="bosque", avatar="pulpo-bateria")
    assert client.post("/touch/api/select", json={"profile_id": pid}).status_code == 200
    r = client.get("/touch/perfil")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert '<html lang="es" data-theme="bosque">' in html
    assert "touch/avatars/pulpo-bateria.svg" in html
    for avatar in state.profile_manager.AVATARS:
        assert f'touch/avatars/{avatar}.svg' in html
    assert 'aria-label="Piano"' in html and 'aria-label="Batería"' in html
    for theme in state.profile_manager.THEMES:
        assert f'data-theme="{theme}"' in html


def test_profile_page_escapes_name(env):
    client, state = env
    _with_pin(client)
    pid = state.profile_manager.create_profile("<script>a()</script>")  # 20 chars, the maximum
    assert client.post("/touch/api/select", json={"profile_id": pid}).status_code == 200
    html = client.get("/touch/perfil").get_data(as_text=True)
    assert "<script>a()" not in html
    assert "&lt;script&gt;a()&lt;/script&gt;" in html


def test_every_avatar_has_a_spanish_name():
    from lib.profile_manager import ProfileManager
    from webinterface.views_touch import AVATAR_NAMES
    assert set(AVATAR_NAMES) == set(ProfileManager.AVATARS)
    assert all(name and name[0].isupper() for name in AVATAR_NAMES.values())


def test_admin_users_page_renders(env):
    client, _ = env
    _with_pin(client)
    r = client.get("/touch/admin/usuarios")
    assert r.status_code == 200 and "Usuarios" in r.get_data(as_text=True)


def test_touch_static_assets_served(env):
    client, _ = env
    for name in ("touch.css", "themes.css", "touch.js"):
        assert client.get(f"/static/touch/{name}").status_code == 200


def test_all_avatar_files_exist():
    from lib.profile_manager import ProfileManager
    assert len(ProfileManager.AVATARS) == 20
    for avatar in ProfileManager.AVATARS:
        path = os.path.join(STATIC, "avatars", f"{avatar}.svg")
        assert os.path.isfile(path), avatar
        with open(path, encoding="utf-8") as f:
            svg = f.read()
        assert 'viewBox="0 0 128 128"' in svg, avatar
        assert "<text" not in svg and "href" not in svg, avatar
        assert os.path.getsize(path) < 4096, avatar
        colors = {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}", svg)}
        assert 2 <= len(colors) <= 4, (avatar, colors)


def test_themes_css_has_all_ids():
    from lib.profile_manager import ProfileManager
    blocks = _theme_blocks()
    assert set(blocks) == set(ProfileManager.THEMES)
    for theme_id, variables in blocks.items():
        for var in THEME_VARS:
            assert var in variables, (theme_id, var)


def test_theme_contrast():
    for theme_id, v in _theme_blocks().items():
        assert _contrast(v["--text"], v["--bg"]) >= 4.5, theme_id
        assert _contrast(v["--on-accent"], v["--accent"]) >= 4.5, theme_id
        assert _contrast(v["--text"], v["--surface"]) >= 4.5, theme_id
        assert _contrast(v["--text-muted"], v["--bg"]) >= 4.5, theme_id
        # PIN pad / keyboard messages: errors in --accent, success in --text, both on --bg.
        assert _contrast(v["--accent"], v["--bg"]) >= 4.5, theme_id


def test_message_colors_use_contrast_checked_variables():
    with open(os.path.join(STATIC, "touch.css"), encoding="utf-8") as f:
        css = f.read()
    rules = re.findall(r"([^{}]*(?:pin-msg|kbd-msg)[^{}]*)\{([^}]*)\}", css)
    assert rules
    for selector, body in rules:
        for color in re.findall(r"(?<![-\w])color\s*:\s*([^;]+);", body):
            assert color.strip() in ("var(--accent)", "var(--text)"), (selector.strip(), color)


@pytest.mark.skipif(os.environ.get("PLV_DEV") == "1", reason="dev routes enabled in this run")
def test_sample_sheet_hidden_outside_dev_mode(env):
    client, _ = env
    assert client.get("/touch/dev/muestrario").status_code == 404


def test_sample_sheet_available_in_dev_mode(tmp_path):
    code = (
        "import sys; sys.path.insert(0, 'tests')\n"
        "from touch_harness import make_client\n"
        f"client, _ = make_client({str(tmp_path)!r})\n"
        "r = client.get('/touch/dev/muestrario')\n"
        "html = r.get_data(as_text=True)\n"
        "assert r.status_code == 200, r.status_code\n"
        "assert 'cohete-notas' in html and 'data-theme=\"caramelo\"' in html\n"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                            env={**os.environ, "PLV_DEV": "1"}, timeout=60)
    assert result.returncode == 0, result.stderr[-2000:]


def test_classic_index_loads_admin_pin_script_first(env):
    client, _ = env
    _with_pin(client)
    assert client.post("/touch/api/admin/login", json={"pin": "1234"}).status_code == 200
    r = client.get("/?antigua")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    tag = '/static/js/admin_pin.js"></script>'
    assert tag in html
    assert "defer" not in html[html.index("admin_pin.js") - 80: html.index("admin_pin.js") + 60].split("<script")[-1]
    # patched before the other app scripts and before jQuery
    assert html.index("admin_pin.js") < html.index("jquery-1.11.1.min.js") < html.index("static/index.js")
    assert html.index("admin_pin.js") < html.index("js/ui.js")


def test_admin_users_back_button_returns_to_hub(env):
    # Phase 3: logging out moved to the admin hub; "Volver" goes back to it.
    client, _ = env
    _with_pin(client)
    html = client.get("/touch/admin/usuarios").get_data(as_text=True)
    back = re.search(r'<[^>]*aria-label="Volver"[^>]*>', html).group(0)
    assert 'href="/touch/admin"' in back
    assert "logout()" not in back


@pytest.fixture
def bench_env(tmp_path):
    from webinterface import webinterface
    songs = tmp_path / "Songs"
    songs.mkdir()
    (songs / "b.mid").write_bytes(b"")
    (songs / "a.mid").write_bytes(b"")
    webinterface.config["PLV_SONGS_DIR"] = str(songs)
    yield make_client(str(tmp_path))
    webinterface.config.pop("PLV_SONGS_DIR", None)


def test_bench_page_is_open_and_loads_staff_js(bench_env):
    client, _ = bench_env
    r = client.get("/touch/banco?song=a.mid&secs=30")  # no PIN, no profile, no admin
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "touch/staff.js" in html
    assert '"secs": 30' in html and '"song": "a.mid"' in html


def test_bench_page_defaults_to_first_song_and_clamps_secs(bench_env):
    client, _ = bench_env
    html = client.get("/touch/banco?secs=abc").get_data(as_text=True)
    assert '"song": "a.mid"' in html and '"secs": 60' in html
    assert '"secs": 5' in client.get("/touch/banco?secs=1").get_data(as_text=True)


def test_bench_page_song_is_json_escaped(bench_env):
    client, _ = bench_env
    html = client.get("/touch/banco", query_string={"song": "</script><b>x.mid"}).get_data(as_text=True)
    assert "</script><b>" not in html
    assert "\\u003c/script\\u003e" in html


OLD_PAGES = ("/", "/home", "/ledsettings", "/ledanimations", "/songs", "/sequences", "/ports",
             "/network", "/practice")


def _assert_old_page_hidden(client, redirect_to, error):
    r = client.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith(redirect_to) and (
        redirect_to != "/touch" or "primer" not in r.headers["Location"])
    for path in OLD_PAGES[1:]:  # SPA fragments: 403 JSON so admin_pin.js asks for the PIN
        r = client.get(path)
        assert r.status_code == 403, path
        assert r.get_json() == {"success": False, "error": error}, path


def test_old_web_pages_are_hidden_without_adult_session(env):
    client, _ = env
    _assert_old_page_hidden(client, "/touch/primer-pin", "pin_not_set")  # no PIN set yet
    _with_pin(client)
    client.post("/touch/api/admin/logout")  # setting the first PIN also opens an adult session
    _assert_old_page_hidden(client, "/touch", "admin_required")  # PIN set, session lapsed


def test_old_web_pages_open_for_an_adult(env):
    client, _ = env
    _with_pin(client)
    assert client.post("/touch/api/admin/login", json={"pin": "1234"}).status_code == 200
    assert client.get("/").headers["Location"].endswith("/touch")   # the bare address: our screens
    for path in ("/?antigua",) + OLD_PAGES[1:]:
        assert client.get(path).status_code == 200, path
    client.post("/touch/api/admin/logout")
    assert client.get("/home").status_code == 403
    assert client.get("/").status_code == 302


def test_pages_ask_the_browser_not_to_offer_translation(env):
    client, _ = env
    html = client.get("/touch", follow_redirects=True).get_data(as_text=True)
    assert '<meta name="google" content="notranslate">' in html
