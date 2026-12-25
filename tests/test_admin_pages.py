"""Touch admin pages: hub, hand colours and system."""
import os
import re

import pytest

from touch_harness import ROOT, make_client

PAGES = {
    "/touch/admin": "Administración",
    "/touch/admin/colores": "Colores de manos",
    "/touch/admin/sistema": "Sistema",
    "/touch/admin/canciones": "Canciones",
    "/touch/admin/tira": "Tira LED",
    "/touch/admin/midi": "MIDI",
    "/touch/admin/red": "Red",
    "/touch/admin/luces/mas": "Luces avanzadas",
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


def test_hub_has_the_seven_tiles_and_footer(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin")
    for label in ("Usuarios", "Luces", "Canciones", "Tira LED", "MIDI", "Red",
                  "Sistema"):
        assert re.search(r'class="hub-label">\s*' + re.escape(label) + r"\s*<", html), label
    assert len(re.findall(r'class="hub-label"', html)) == 7
    assert "Web completa" not in html
    for href in ("tira", "midi", "red"):
        assert 'href="/touch/admin/%s"' % href in html
    assert 'href="/touch/admin/usuarios"' in html
    assert 'href="/touch/admin/colores"' not in html      # inside Luces
    assert 'href="/touch/admin/sistema"' in html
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
                           ("restart_rpi", "Reiniciar el equipo"), ("turnoff_rpi", "Apagar el equipo")):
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
                   "Reiniciando… tarda menos de un minuto", "Reiniciando… tarda un par de minutos",
                   "Apagando… cuando se apague la luz verde del equipo, ya puedes desenchufarla"):
        assert phrase in text, phrase


def test_error_texts_for_phase3_codes():
    with open(os.path.join(ROOT, "webinterface", "static", "touch", "touch.js"), encoding="utf-8") as f:
        js = f.read()
    expected = {
        "invalid_song": "Esa canción no se puede usar",
        "exists": "Ya hay una canción con ese nombre",
        "not_midi": "El archivo no es un MIDI válido",
        "too_large": "El archivo es demasiado grande (máx. 5 MB)",
        "song_in_use": "Esa canción está sonando; párala primero",
        "invalid_field": "Algún dato no es válido",
        "catalog_error": "No se pudo guardar el catálogo",
        "bad_name": "Cambia el nombre del archivo: no puede llevar & # % + ' \\\"",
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
    for text in ("Brillo al tocar", "Color al tocar libremente", "Al soltar la tecla", "Color de cada mano", "Apagar luces"):
        assert text in html, text
    assert 'href="/touch/admin/colores"' in html and "animate(" not in html   # animations: home screen only
    assert "clean_ledstrip" in open(os.path.join(ROOT, "webinterface", "static", "touch", "touch.js"),
                                    encoding="utf-8").read()
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|x-html", html)
    assert re.search(r'<a [^>]*href="/touch/admin/luces/mas"[^>]*>\s*Más opciones', html)


def test_lights_page_redirects_without_pin_and_hub_tile_is_active(env):
    client, _ = env
    r = client.get("/touch/admin/luces")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/primer-pin")
    _with_pin(client)
    hub = _html(client, "/touch/admin")
    tile = re.search(r'<a class="hub-tile[^"]*" href="/touch/admin/luces">', hub)
    assert tile, "Luces tile must be a link once the page exists"


MIDI = b"MThd\x00\x00\x00\x06\x00\x00\x00\x01\x01\xe0MTrk\x00\x00\x00\x04\x00\xff\x2f\x00"


def _touch_js():
    with open(os.path.join(ROOT, "webinterface", "static", "touch", "touch.js"), encoding="utf-8") as f:
        return f.read()


def test_songs_admin_page(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/canciones")
    assert re.search(r'<h1 class="hello">\s*Canciones', html)
    assert "Modo adulto" in html and 'data-theme="noche"' in html
    back = re.search(r'<[^>]*aria-label="Volver"[^>]*>', html).group(0)
    assert 'href="/touch/admin"' in back
    for text in ("Editar", "Borrar", "Buscar", "Título", "Género", "Nivel", "Manos",
                 "Sección", "Lección", "Curso", "Repertorio", "Guardar", "sin nivel"):
        assert text in html, text
    # Uploading is done from a phone or a computer: here it would open the system's file explorer.
    assert 'type="file"' not in html and "Subir canción" not in html and "openQr()" in html
    assert "adminSongs(" in html
    js = _touch_js()
    songs = js[js.index("function adminSongs"):]
    for path in ("/touch/api/admin/songs/delete",
                 "/touch/api/admin/songs/update"):
        assert path in songs, path
    assert "Se borrará “" in songs and "” y las puntuaciones y favoritas de todos en esa canción. No se puede deshacer." in songs
    assert "FormData" in js
    assert "symbols: true" in songs and 'SONG_GONE = "Esa canción ya no existe"' in js and "toast(SONG_GONE)" in songs
    # Only the title asks for the «123» layer; other keyboard callers keep letters only.
    assert len(re.findall(r"requestText\(\{ title[^}]*symbols: true", js)) == 1
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|x-html", html)


def test_songs_admin_page_redirects_without_pin_and_hub_tile_is_active(env):
    client, _ = env
    r = client.get("/touch/admin/canciones")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/primer-pin")
    _with_pin(client)
    hub = _html(client, "/touch/admin")
    assert re.search(r'<a class="hub-tile[^"]*" href="/touch/admin/canciones">', hub)


def test_admin_song_list_route(env, tmp_path):
    """The admin list works without a selected profile (e.g. from a phone) and is guarded."""
    from webinterface import webinterface
    client, st = env
    songs = tmp_path / "Songs"
    songs.mkdir(exist_ok=True)
    (songs / "a.mid").write_bytes(MIDI)
    webinterface.config["PLV_SONGS_DIR"] = str(songs)
    try:
        st.admin_auth.set_pin("1234")
        assert client.get("/touch/api/admin/songs").status_code in (401, 403)
        assert client.post("/touch/api/admin/login", json={"pin": "1234"}).status_code == 200
        r = client.get("/touch/api/admin/songs")
        assert r.status_code == 200
        data = r.get_json()
        assert data["success"] is True
        assert [s["file"] for s in data["songs"]] == ["a.mid"]
        assert data["songs"][0]["genre"] == "Sin clasificar"
    finally:
        webinterface.config.pop("PLV_SONGS_DIR", None)


def test_system_page_has_update_row(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/sistema")
    assert "Buscar actualización" in html
    assert 'updateTap()' in html


def test_hub_system_tile_can_show_new_version(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin")
    assert 'x-show="updateAvailable"' in html and "Versión nueva" in html


def test_tira_page(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/tira")
    assert re.search(r'<h1 class="hello">\s*Tira LED', html)
    assert "Modo adulto" in html and 'data-theme="noche"' in html
    assert 'href="/touch/admin"' in html
    assert "touch/admin_tira.js" in html and 'x-data="adminTira()"' in html
    for text in ("Tamaño y posición", "Alineado con las teclas", "Avanzado",
                 "Cantidad de luces", "Luces por metro", "Desplazamiento", "Sentido de la tira",
                 "Corrección de color (gamma)", "Notas que se saltan", "Pin de datos", "Limpiar la tira",
                 "Consumo estimado",
                 "Alineado automático", "No hay tecla", "Deshacer", "Guardar", "Cancelar"):
        assert text in html, text
    assert "Corrige los colores para que los tonos suaves no se vean demasiado fuertes" in html
    assert not re.search(r"<select|type=\"(color|range)\"|innerHTML|outerHTML|insertAdjacentHTML|x-html", html)


def test_tira_page_redirects_without_pin(env):
    client, _ = env
    r = client.get("/touch/admin/tira")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/primer-pin")


def test_get_settings_reports_the_led_pin(env):
    client, st = env
    _with_pin(client)
    values = {"led_pin": "19"}
    st.usersettings = type("U", (), {"get_setting_value": lambda self, k: values.get(k, "5")})()
    assert client.get("/api/get_settings").get_json()["led_pin"] == "19"
    values["led_pin"] = None
    assert client.get("/api/get_settings").get_json()["led_pin"] == "18"


def test_midi_page(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/midi")
    assert re.search(r'<h1 class="hello">\s*MIDI', html)
    assert "Modo adulto" in html and 'data-theme="noche"' in html
    assert 'href="/touch/admin"' in html
    assert "touch/admin_midi.js" in html and 'x-data="adminMidi()"' in html
    for text in ("Puertos", "Modo y opciones", "Monitor", "Buscar de nuevo", "Piano", "Ordenador",
                 "Cambiar al otro modo", "Mandar el piano al ordenador", "Bloquear volumen y sonidos del ordenador",
                 "Reiniciar conexión por red (RTP-MIDI)", "Empezar a mirar", "Pausar", "Borrar",
                 "Todos"):
        assert text in html, text
    assert not re.search(r"<select|type=\"(color|range)\"|innerHTML|outerHTML|insertAdjacentHTML|x-html", html)


def test_midi_page_redirects_without_pin(env):
    client, _ = env
    r = client.get("/touch/admin/midi")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/primer-pin")


def test_lights_more_page(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/luces/mas")
    assert re.search(r'<h1 class="hello">\s*Luces avanzadas', html)
    assert "Modo adulto" in html and 'data-theme="noche"' in html
    assert 'href="/touch/admin/luces"' in html
    assert "touch/admin_luces_mas.js" in html and 'x-data="adminLucesMas()"' in html
    for text in ("Color", "Al pulsar", "Fondo y lados", "Sin tocar", "Presets", "Luz de fondo",
                 "Apagar al estar quieto", "Luces de los lados", "Cómo se colorean las luces",
                 "Color de las teclas", "Colores y zonas", "Añadir color", "Cambiar de color en cada nota",
                 "Colores del arcoíris", "Colores por fuerza", "Color al tocar despacio", "Color al tocar deprisa",
                 "Notas para ir", "Color del principio", "Color del final", "Escala", "Mayor", "Menor",
                 "Qué hace la luz al pulsar", "Velocidad del pulso", "Rapidez del parpadeo",
                 "Velocidad de esta animación", "Animación cuando nadie toca", "Qué animación sale",
                 "Horario de la animación", "Añadir horario", "Salvapantallas tras", "Apagar la pantalla tras",
                 "Cargar", "Guardar encima", "Guardar como", "Renombrar", "Borrar", "web antigua"):
        assert text in html, text
    assert not re.search(r"<select|type=\"(color|range)\"|innerHTML|outerHTML|insertAdjacentHTML|x-html", html)


def test_lights_more_page_redirects_without_pin(env):
    client, _ = env
    r = client.get("/touch/admin/luces/mas")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/primer-pin")


def test_get_settings_reports_every_light_speed(env):
    client, st = env
    _with_pin(client)
    values = {"mode": "Normal", "fadingspeed": "1500", "velocity_speed": "3000", "pedal_speed": "4000"}
    st.usersettings = type("U", (), {"get_setting_value": lambda self, k: values.get(k, "5")})()
    data = client.get("/api/get_settings").get_json()
    assert (data["fadingspeed"], data["velocity_speed"], data["pedal_speed"]) == ("1500", "3000", "4000")


def test_red_page(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/red")
    assert re.search(r'<h1 class="hello">\s*Red', html)
    assert "Modo adulto" in html and 'data-theme="noche"' in html
    assert 'href="/touch/admin"' in html
    assert "touch/admin_red.js" in html and 'x-data="adminRed()"' in html
    for text in ("Wi-Fi", "Nombre y punto de acceso", "Buscar de nuevo", "Desconectar y crear punto de acceso",
                 "Redes que veo", "No disponible en este equipo", "Nombre del equipo en la red",
                 "Punto de acceso del equipo", "Clave del punto de acceso", "tendrán que volver a conectarse"):
        assert text in html, text
    assert not re.search(r"<select|type=\"(color|range)\"|innerHTML|outerHTML|insertAdjacentHTML|x-html", html)


def test_red_page_redirects_without_pin(env):
    client, _ = env
    r = client.get("/touch/admin/red")
    assert r.status_code == 302 and r.headers["Location"].endswith("/touch/primer-pin")


def test_red_endpoints_on_this_equipment_answer_a_json_error_the_page_handles(env):
    """On the dev Mac (PlatformNull) the old endpoints raise → HTTP 500 and the page shows «no disponible»."""
    from lib.platform import PlatformNull
    from webinterface import app_state
    client, _ = env
    _with_pin(client)
    assert client.post("/touch/api/admin/login", json={"pin": "1234"}).status_code == 200
    old = app_state.platform
    app_state.platform = PlatformNull()
    client.application.config["PROPAGATE_EXCEPTIONS"] = False
    try:
        assert client.get("/api/get_wifi_list").status_code == 500
        assert client.get("/api/get_local_address").status_code == 500
        r = client.get("/api/change_setting?setting_name=hotspot_password&value=12345678")
        assert r.status_code == 200 and r.get_json()["success"] is False
    finally:
        app_state.platform = old
        client.application.config["PROPAGATE_EXCEPTIONS"] = None


def test_change_local_address_keeps_names_ending_in_local_letters(monkeypatch):
    """rstrip('.local') used to eat trailing l, o, c, a, '.' from the name («piano» → «pian»)."""
    import subprocess
    from lib.platform import PlatformRasp
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    monkeypatch.setattr("builtins.open", lambda *a, **k: (_ for _ in ()).throw(IOError("no /etc/hosts here")))
    assert PlatformRasp.change_local_address("piano") is False
    assert calls[0] == ["sudo", "hostnamectl", "set-hostname", "piano"]
    calls.clear()
    PlatformRasp.change_local_address("casa.local")
    assert calls[0][-1] == "casa"


def test_system_page_tabs_and_extras(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/sistema")
    assert "touch/admin_system.js" in html and 'x-data="adminSystemFull()"' in html
    for text in ("Acciones", "Estado", "Registros", "Ajustes", "Actualizar", "últimas líneas",
                 "Zona horaria", "Pantallita del equipo", "Tipo de pantallita",
                 "Volver a los ajustes de fábrica", "Web antigua (grabar, metrónomo, secuencias)",
                 "Buscar actualización", "Reiniciar el programa", "Reiniciar el equipo", "Apagar el equipo",
                 "No disponible en este equipo", "Se actualiza solo"):
        assert text in html, text
    for call in ("setTab('estado')", "setTab('registros')", "setTab('ajustes')", "factoryReset()", "openOldWeb()",
                 "updateTap()", "run('restart_rpi')"):
        assert call in html, call
    assert not re.search(r"<select|type=\"(color|range)\"|innerHTML|outerHTML|insertAdjacentHTML|x-html", html)


def test_system_extra_script_has_no_inner_html_and_uses_the_real_endpoints():
    with open(os.path.join(ROOT, "webinterface", "static", "touch", "admin_system.js"), encoding="utf-8") as f:
        js = f.read()
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|x-html", js)
    for needle in ("/api/get_homepage_data", "/api/get_logs?last_logs=", "/api/get_timezones",
                   '"timezone"', '"screen_on"', '"display_type"', '"reset_to_default"', 'location.href = "/?antigua"'):
        assert needle in js, needle
    # the status refresh only runs while the tab is showing
    assert "visibilityState" in js


def test_hotspot_password_is_not_in_open_get_settings_and_its_read_needs_admin(env):
    client, _ = env
    _with_pin(client)
    client.post("/touch/api/admin/logout")
    assert "hotspot_password" not in client.get("/api/get_settings").get_json()
    r = client.get("/api/get_hotspot_password")
    assert r.status_code == 403 and r.get_json()["error"] == "admin_required"
    assert client.post("/touch/api/admin/login", json={"pin": "1234"}).status_code == 200
    assert "hotspot_password" not in client.get("/api/get_settings").get_json()
    r = client.get("/api/get_hotspot_password")
    assert r.status_code == 200 and r.get_json()["success"] is True
    assert isinstance(r.get_json()["hotspot_password"], str)


def test_hotspot_password_read_without_pin_set_is_refused(env):
    client, _ = env
    r = client.get("/api/get_hotspot_password")
    assert r.status_code == 403 and r.get_json()["error"] == "pin_not_set"


def test_change_hotspot_password_never_logs_the_password(monkeypatch):
    import subprocess
    import lib.platform as plat
    from lib.platform import PlatformRasp
    secret = "s3cr3t-pass-9"
    lines = []

    class FakeLogger:
        def __getattr__(self, name):
            return lambda msg, *a, **k: lines.append(str(msg))

    monkeypatch.setattr(plat, "logger", FakeLogger())
    monkeypatch.setattr(plat.time, "sleep", lambda s: None)
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: None)
    assert PlatformRasp.change_hotspot_password(secret) is True

    def boom(cmd, **kw):
        raise subprocess.CalledProcessError(4, cmd)
    monkeypatch.setattr(subprocess, "run", boom)
    assert PlatformRasp.change_hotspot_password(secret) is False
    assert lines and not any(secret in line for line in lines)


def test_tira_advanced_has_the_power_estimate_steppers(env):
    client, _ = env
    _with_pin(client)
    html = _html(client, "/touch/admin/tira")
    for label in ("Consumo de cada color", "Consumo de una luz apagada", "Voltios de la fuente"):
        assert label in html
    for key in ("ma_per_channel", "idle_ma", "supply_voltage"):
        assert f"bump('{key}'" in html
