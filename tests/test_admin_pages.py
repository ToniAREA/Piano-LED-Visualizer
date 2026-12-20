"""Touch admin pages: hub, hand colours and system."""
import os
import re

import pytest

from touch_harness import ROOT, make_client

PAGES = {
    "/touch/admin": "Administración",
    "/touch/admin/colores": "Colores de manos",
    "/touch/admin/sistema": "Sistema",
}


@pytest.fixture
def env(tmp_path):
    return make_client(str(tmp_path))


def _with_pin(client, pin="1234"):
    assert client.post("/touch/api/admin/first_pin", json={"pin": pin}).status_code == 200


def _html(client, path):
    r = client.get(path)
    assert r.status_code == 200, path
    return r.get_data(as_text=True)


def test_admin_pages_redirect_to_first_pin_when_unset(env):
    client, _ = env
    for path in PAGES:
        r = client.get(path)
        assert r.status_code == 302 and r.headers["Location"].endswith("/touch/primer-pin")


def test_admin_pages_render_with_title_and_adult_badge(env):
    client, _ = env
    _with_pin(client)
    for path, title in PAGES.items():
        html = _html(client, path)
        assert re.search(r'<h1 class="hello">\s*' + re.escape(title), html), path
        assert "Modo adulto" in html
        assert 'data-theme="noche"' in html


def test_admin_pages_have_no_inner_html(env):
    client, _ = env
    _with_pin(client)
    for path in list(PAGES) + ["/touch/admin/usuarios"]:
        html = _html(client, path)
        assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|x-html", html), path


def test_hub_has_the_six_tiles_and_footer(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin")
    for label in ("Usuarios", "Colores de manos", "Luces", "Canciones", "Sistema", "Web completa"):
        assert re.search(r'class="hub-label">\s*' + re.escape(label) + r"\s*<", html), label
    assert 'href="/touch/admin/usuarios"' in html
    assert 'href="/touch/admin/colores"' in html
    assert 'href="/touch/admin/sistema"' in html
    assert 'href="/"' in html
    assert "Cambiar PIN" in html and "changePin()" in html
    assert "Salir de administración" in html
    back = re.search(r'<[^>]*aria-label="Salir de administración"[^>]*>', html).group(0)
    assert "logout()" in back


def test_picker_settings_opens_the_hub():
    with open(os.path.join(ROOT, "webinterface", "static", "touch", "touch.js"), encoding="utf-8") as f:
        js = f.read()
    picker = js[js.index("function pickerPage"):js.index("function profilePage")]
    assert 'window.location.href = "/touch/admin";' in picker
    assert "/touch/admin/usuarios" not in picker


def test_users_back_button_returns_to_hub(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/usuarios")
    back = re.search(r'<[^>]*aria-label="Volver"[^>]*>', html).group(0)
    assert 'href="/touch/admin"' in back
    assert "logout()" not in back


def test_system_page_buttons_reference_the_three_settings(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/sistema")
    for setting, label in (("restart_visualizer", "Reiniciar el programa"),
                           ("restart_rpi", "Reiniciar la Pi"), ("turnoff_rpi", "Apagar la Pi")):
        assert f"run('{setting}')" in html
        assert label in html


def test_colors_and_system_texts():
    base = os.path.join(ROOT, "webinterface")
    sources = []
    for rel in ("static/touch/touch.js", "templates/touch/admin_colors.html",
                "templates/touch/admin_system.html"):
        with open(os.path.join(base, rel), encoding="utf-8") as f:
            sources.append(f.read())
    text = "\n".join(sources)
    assert "/touch/api/admin/hand_colors" in sources[0]
    for phrase in ("Colores guardados", "Las dos manos tendrán el mismo color",
                   "Reiniciando… espera un minuto",
                   "Apagando… cuando se apague la luz verde de la Pi, ya puedes desenchufarla"):
        assert phrase in text, phrase


def test_error_texts_for_phase3_codes():
    with open(os.path.join(ROOT, "webinterface", "static", "touch", "touch.js"), encoding="utf-8") as f:
        js = f.read()
    expected = {
        "invalid_song": "Esa canción no se puede usar.",
        "exists": "Ya hay una canción con ese nombre.",
        "not_midi": "El archivo no es un MIDI válido.",
        "too_large": "El archivo es demasiado grande (máx. 5 MB).",
        "song_in_use": "Esa canción está sonando; párala primero.",
        "invalid_field": "Algún dato no es válido.",
        "catalog_error": "No se pudo guardar el catálogo.",
    }
    for code, text in expected.items():
        assert f'{code}: "{text}"' in js, code
    assert re.search(r'invalid_color: "[^"]+"', js)


def test_status_reports_a_server_id(env):
    client, _ = env
    a = client.get("/touch/api/admin/status").get_json()
    b = client.get("/touch/api/admin/status").get_json()
    assert a["server_id"] and a["server_id"] == b["server_id"]


def test_lights_page(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/luces")
    assert re.search(r'<h1 class="hello">\s*Luces', html)
    assert "Modo adulto" in html and 'data-theme="noche"' in html
    assert 'href="/touch/admin"' in html
    for text in ("Brillo", "Color de las teclas", "Al pulsar teclas", "Animaciones", "Apagar luces", "Parar animación"):
        assert text in html, text
    for anim in ("rainbow", "breathing", "fireworks", "aurora", "fireplace", "stop"):
        assert f"'{anim}'" in html, anim
    assert "clean_ledstrip" in open(os.path.join(ROOT, "webinterface", "static", "touch", "touch.js"),
                                    encoding="utf-8").read()
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|x-html", html)


def test_lights_page_redirects_without_pin_and_hub_tile_is_active(env):
    client, _ = env
    r = client.get("/touch/admin/luces")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/primer-pin")
    _with_pin(client)
    hub = _html(client, "/touch/admin")
    tile = re.search(r'<a class="hub-tile[^"]*" href="/touch/admin/luces">', hub)
    assert tile, "Luces tile must be a link once the page exists"
