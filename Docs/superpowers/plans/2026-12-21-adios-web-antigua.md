# Adiós a la web antigua — plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Steps use `- [ ]`.

**Goal:** Pasar todas las funciones de la web antigua (salvo grabar, metrónomo, secuencias y
`practice_tool_url`) a pantallas táctiles de Administración, y esconder la web antigua.

**Architecture:** Pantallas Alpine nuevas (plantilla + JS propio) sobre los endpoints `/api/...`
existentes, ya protegidos por `webinterface/admin_guard.py`. Rutas de página en
`webinterface/views_touch.py` junto a las demás `/touch/admin/...`.

**Tech Stack:** Flask/Jinja2, Alpine.js 2.7.3 (no Alpine 3: `x-data` con función global,
`x-init`), CSS en `webinterface/static/touch/touch.css`, pytest, node --test.

**Spec:** Docs/superpowers/specs/2026-12-21-adios-web-antigua-design.md

## Global Constraints

- Pantalla 800×480: ninguna página con scroll horizontal; `document.body.scrollHeight` 480 (el
  scroll vertical, si hace falta, dentro de un contenedor del cuerpo, no del body).
- Objetivos táctiles ≥ 56 px de alto. Sin `<select>` ni `<input type=color|range>` nativos:
  botones, listas de opciones, paletas y botones ±.
- Todo el texto visible en español, frases cortas para un adulto no técnico; cada ajuste técnico
  lleva una línea «para qué sirve».
- Todas las páginas nuevas: `adminPageInit` (PIN), insignia «Modo adulto», botón Volver al
  menú de Administración, `theme=PICKER_THEME` (noche). Sin `innerHTML`/`x-html`
  (`test_admin_pages_have_no_inner_html`).
- Cambios de ajustes con `Touch.adminGet("/api/change_setting?setting_name=…&value=…")`
  (o los endpoints existentes); errores → `Touch.toast(Touch.errorText(...))`; PIN cancelado
  silencioso (como `adminLights.send`).
- No modificar `lib/learnmidi.py`. No tocar `data/`, `Songs/` del repo en pruebas.
- Pruebas: `PATH=/opt/homebrew/bin:$PATH .venv/bin/pytest -q` y
  `/opt/homebrew/bin/node --test tests/js/*.test.mjs` (glob obligatorio). Todo en verde.
- Commits por tarea, mensaje en español, terminando en
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Rama `feature/modo-tactil`.
  Nunca push.

## Review Focus

- Ajuste que el backend rechaza o valor fuera de rango: la pantalla avisa y recarga el valor
  real (no se queda mostrando uno falso).
- Sesión de adulto caducada a mitad de una pantalla: aparece el PIN y se reintenta (adminGet).
- Pantalla abierta en el Mac (PlatformNull): Red/Sistema no revientan; muestran «no disponible».
- Listas largas (redes Wi-Fi, puertos MIDI, presets, registros) caben con scroll interno.
- Textos con comillas, acentos o `<` en nombres (redes, presets): se muestran como texto.

---

### Task 1: Menú de 8 tarjetas y rutas de las pantallas nuevas

**Files:** Modify `webinterface/templates/touch/admin_hub.html`, `webinterface/views_touch.py`,
`webinterface/static/touch/touch.css`, `webinterface/static/touch/touch.js` (sólo exportar
ayudantes que falten en `window.Touch`: `adminPageInit`, `leaveAdmin`, `toastNextPage`,
`statusWithTimeout` si se necesitan), `webinterface/templates/touch/_icons.html` (iconos nuevos:
`strip`, `midi`, `wifi`). Create `webinterface/templates/touch/admin_page.html` (macro/base de
página de admin: barra con Volver + título + insignia) si simplifica. Tests:
`tests/test_admin_pages.py`.

**Interfaces — Produces:** rutas GET `/touch/admin/tira`, `/touch/admin/midi`,
`/touch/admin/red`, `/touch/admin/luces/mas` (mismas reglas que `touch_admin_lights_page`: sin
PIN fijado → `/touch/primer-pin`); plantillas placeholder que las tareas siguientes rellenan.
Menú: Usuarios, Colores de manos, Luces, Canciones, Tira LED, MIDI, Red, Sistema en rejilla 4×2
sin «Web completa». La insignia «Versión nueva» de Sistema se conserva.

- [ ] Pruebas: `PAGES` incluye las 4 rutas nuevas con títulos «Tira LED», «MIDI», «Red»,
  «Luces avanzadas»; el menú tiene exactamente esas 8 etiquetas y no «Web completa»; rejilla
  verificada a 800×480 (scrollHeight 480).
- [ ] Implementar, pruebas en verde, commit.

### Task 2: Tira LED (`/touch/admin/tira`)

Ajustes (`change_setting`): `led_count`, `leds_per_meter`, `shift`, `reverse`, `skipped_notes`,
`note_offsets`/`add_note_offset`/`remove_note_offset`/`update_note_offset`/`append_note_offset`,
`led_gamma`, `led_pin`, `backlight_brightness`, `backlight_color`, `disable_backlight_on_idle`,
`sides_color_mode`, `sides_color`, `clean_ledstrip`. Lectura: `/api/get_settings`,
`/api/get_led_power`. Asistente de alineado: `/api/led_calibration` (leer cómo lo usa
`templates/ledsettings.html` + su JS en `static/js/`).

- [ ] Pruebas de plantilla y de la lógica JS pura (formato de valores, validación de rangos).
- [ ] Implementar `admin_tira.html` + `static/touch/admin_tira.js`; revisión a 800×480; commit.

### Task 3: MIDI (`/touch/admin/midi`)

`/api/get_ports`, `/api/switch_ports`, `change_setting` `piano_port`/`input_port`,
`computer_port`/`play_port`, `secondary_input_port`, `midi_mode`, `forward_piano_to_computer`,
`suppress_computer_control`, `restart_rtp`, `show_midi_events` (monitor: ver cómo lo pinta
`templates/ports.html`).

- [ ] Pruebas, implementar `admin_midi.html` + `admin_midi.js`, revisión visual, commit.

### Task 4: Luces avanzadas (`/touch/admin/luces/mas`) y botón «Más opciones» en Luces

Modo de color (`color_mode` y todos sus parámetros de la lista de `change_setting`), efecto al
pulsar (`light_mode`, `fading_speed`, `velocity_speed`, `pedal_speed`, `pulse_*`), animaciones
(`/api/change_animation_speed`, `led_animation`, `led_animation_speed`, `animation_delay`,
`idle_timeout_minutes`, `screensaver_delay`, `screen_off_delay`,
`/api/get_idle_animation_settings`, `/api/save_idle_animation_schedule`), presets
(`/api/presets`, `/load`, `/delete`, `/rename`; POST `/api/presets` guardar). Colormaps:
`/api/get_colormap_gradients`.

- [ ] Pruebas, implementar (secciones/pestañas: Color · Al pulsar · Animaciones · Presets),
  revisión visual, commit.

### Task 5: Red (`/touch/admin/red`)

`/api/get_wifi_list`, `change_setting` `connect_to_wifi` (ver parámetros en views_api),
`disconnect_wifi`, `/api/get_local_address`, POST `/api/change_local_address`,
`hotspot_password`. Contraseñas con `Touch.requestText({symbols: true})`. Confirmar antes de
desconectar (se pierde la conexión con la Pi).

- [ ] Pruebas, implementar, revisión visual, commit.

### Task 6: Sistema ampliado

En `admin_system.html`: pestaña o botón «Estado» (`/api/get_homepage_data`: CPU, RAM, disco),
«Registros» (`/api/get_logs?last_logs=N`), «Zona horaria» (`/api/get_timezones`,
`timezone`), «Pantalla LCD» (`display_type`, `screen_on`), «Ajustes de fábrica»
(`reset_to_default`, con confirmación de peligro), y «Web antigua (grabar, metrónomo,
secuencias)» → `/home`. El bloque de actualizar/reiniciar/apagar actual se mantiene.

- [ ] Pruebas, implementar, revisión visual, commit.

### Task 7: Esconder la web antigua

`webinterface/views.py`: las páginas antiguas (`/`, `/home`, `/ledsettings`, `/ledanimations`,
`/songs`, `/sequences`, `/ports`, `/network`, `/practice`) sin sesión de adulto → redirect a
`/touch` (con PIN sin fijar → `/touch/primer-pin`). Con sesión de adulto se sirven como hoy.
La API sigue como está (la pantalla táctil la usa). Docs: `modo_tactil.md`,
`guia-ilustrada.md` (capturas nuevas de las pantallas), `despliegue.md` si menciona la web.

- [ ] Pruebas: sin sesión, cada página antigua → 302 a `/touch`; con sesión → 200.
- [ ] Implementar, docs, capturas, commit.
