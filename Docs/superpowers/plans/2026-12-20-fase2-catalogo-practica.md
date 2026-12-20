# Fase 2 — Catálogo, práctica táctil y partitura en vivo: plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Al elegir usuario se entra en un catálogo táctil de canciones (favoritas, filtros, puntuación). Desde una canción se abre la pantalla de práctica, que maneja el modo de aprendizaje existente y muestra un pentagrama doble que se desplaza en vivo, sincronizado con el motor y con sensación de videojuego.

**Architecture:**
- El servidor añade tres cosas de solo lectura:
  - un extractor de notas del MIDI, alineado índice a índice con `LearnMIDI.notes_time`;
  - un endpoint de estado de práctica (posición, puntuación, fallos, si sigue en marcha);
  - un catálogo (`Songs/catalog.json` mezclado con los archivos reales).
- Las acciones de práctica reutilizan `/api/change_setting`, cuyos ajustes ya están en la lista abierta de la Fase 1.
- El cliente dibuja la partitura una vez, con un renderizador SVG propio de espaciado proporcional al tiempo, en trozos de ≤ 4096 px.
- La partitura se desplaza con `transform: translateX` dentro de `requestAnimationFrame`. La posición se interpola entre sondeos de estado, y los efectos van en un `<canvas>` encima.

**Tech Stack:** Python 3.13, Flask, mido (ya es dependencia), SQLite (`ProfileManager`), Jinja2, Alpine.js 2, SVG y canvas a mano. Los tests de las funciones puras de JS van con `node --test` (Node ≥ 18), lanzados desde pytest con skip si no hay `node`.

**Spec:** `Docs/superpowers/specs/2026-12-20-modo-tactil-aprendizaje-design.md` (§2 objetivos 4, 5 y 5b; §4b catálogo; §7.1 pantallas [2] y [3]; §7.3 permisos).

## Global Constraints

- Pantalla de 800×480, todos los botones ≥ 64 px y sin teclado físico.
- Textos en español.
- CSS propio en `static/touch/`: el bundle de Tailwind está purgado.
- Alpine 2, con factorías globales como en `touch.js`.
- Ningún dato de usuario ni título de canción va a `innerHTML`: se usa `x-text`, `textContent` o el autoescape de Jinja.
- Los temas se aplican con `themes.css`. Los colores de mensajes y de texto deben tener un contraste ≥ 4.5:1 contra `--bg` en los 6 temas (hay test de contraste).
- Pentagrama doble, clave de sol y de fa. Desplazamiento de derecha a izquierda bajo una línea de lectura fija.
- Notas del color de su mano, el mismo de los LED: `hand_colorList[hand_colorR]` para la derecha (canal 1) y `hand_colorList[hand_colorL]` para la izquierda (canal 2). Acierto en verde y fallo en rojo; las siguientes notas, resaltadas.
- «Nombres de notas» (Do Re Mi Fa Sol La Si) dentro de la cabeza: activados por defecto, desactivables por usuario.
- Fluidez: objetivo 60 fps, mínimo aceptable 30 fps en la Pi 4. La partitura se dibuja una vez y se desplaza con `translateX` dentro de `requestAnimationFrame`. Nada de reflow por fotograma.
- Disposición en juego: ~60 % pentagrama, ~25 % mini-teclado, ~15 % barra (parar, velocidad, progreso).
- Sensación de juego:
  - destello y partículas en la línea de lectura al acertar;
  - «combo»;
  - mensajes «¡Perfecto!» y «¡Casi!»;
  - resumen final con estrellas.
- Valores del motor (no se cambian):
  - `practice`: 0 Melodía/esperar, 1 Ritmo, 2 Escuchar.
  - `hands`: 0 Ambas, 1 Derecha, 2 Izquierda.
  - `mute_hand`: 0 No, 1 Derecha, 2 Izquierda.
  - `set_tempo`: 10–200 (%).
  - `start_point` y `end_point`: porcentaje 0–100 de `len(song_tracks)`.
  - `loading`: 0 nada, 1–3 cargando, 4 hecho, 5 error.
- Archivos del original: solo cambios mínimos y aditivos. `lib/learnmidi.py` **no se modifica**.
- `Songs/catalog.json` y los MIDI de la biblioteca no van al repo. Los tests usan directorios temporales y las 4 canciones de ejemplo de `Songs/`.
- Commits con la línea `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. No se hace push.

## Review Focus

1. **Archivos MIDI sin dos pistas de manos** (una sola pista, o 3 o más): las notas se muestran en un color neutro (`--text`) y todo funciona. Lo cubre `test_hand_none_for_other_layouts` en la Tarea 1.
2. **Canciones con nombre no ASCII** («Für Elise», espacios, apóstrofos) en URLs y JSON. Lo cubren `test_song_notes_unicode_name` (Tarea 1) y `test_practice_page_unicode` (Tarea 5).
3. **Ruta de canción maliciosa** (`../`, absoluta) en `song_notes` y en la práctica: se rechaza con 400 `invalid_song`. Lo cubre `test_song_notes_rejects_traversal` (Tarea 1).
4. **Error de carga** (`loading == 5`) **o canción borrada mientras se ve el catálogo**: aparece un mensaje claro y un botón «Volver», nunca una pantalla congelada. Lo cubren `test_state_reports_error` (Tarea 2) y `test_songs_skips_missing_catalog_files` (Tarea 3).
5. **Salir de la práctica con la canción en marcha** («← Canciones», «Cambiar usuario» o recargar): el motor se para (`stop_learning_song`) y los LED no se quedan encendidos. Lo cubre la comprobación manual de la Tarea 6, y `test_practice_page_has_stop_on_leave` en la Tarea 5.

---

## Estructura de archivos

| Archivo | Responsabilidad |
|---|---|
| `lib/song_notes.py` (nuevo) | Extraer notas de un MIDI con la misma remapeo y tiempos que `LearnMIDI.load_midi`. |
| `lib/song_catalog.py` (nuevo) | Leer `Songs/catalog.json`, validarlo y mezclarlo con los `.mid` presentes. |
| `lib/profile_manager.py` (mod.) | Columna `note_names` en `profile_prefs` con migración, y `get_prefs`/`set_prefs` con ella. |
| `webinterface/views_touch.py` (mod.) | Rutas `/touch/api/songs`, `/touch/api/song_notes`, `/touch/api/practice/state` y las páginas `/touch/canciones` y `/touch/practica`. |
| `webinterface/views_api.py` (mod. mínima) | `update_highscore` solo para el perfil actual (o con admin). |
| `webinterface/admin_guard.py` (mod.) | Abrir las rutas GET nuevas de `/touch/api/` si el guard las cubre. Verificarlo. |
| `webinterface/static/touch/staff.js` (nuevo) | Funciones puras: cuantizar duraciones, posición en el pentagrama, nombre de nota, disposición de la tira, construcción del SVG por trozos. |
| `webinterface/static/touch/practice.js` (nuevo) | Pantalla de práctica: controles, sondeo de estado, desplazamiento, efectos, mini-teclado y resumen. |
| `webinterface/static/touch/catalog.js` (nuevo, o dentro de `touch.js` si cabe en ~200 líneas) | Catálogo. |
| `webinterface/templates/touch/catalog.html`, `practice.html`, `banco.html` (nuevos) | Plantillas. |
| `tests/js/*.test.mjs` y `tests/test_js_units.py` (nuevos) | Tests de `staff.js` con `node --test`. |

---

### Task 1: Extractor de notas alineado con el motor

**Files:**
- Create: `lib/song_notes.py`
- Modify: `webinterface/views_touch.py`, y `webinterface/admin_guard.py` si hace falta
- Test: `tests/test_song_notes.py`

**Interfaces:**
- Produces:
  - `extract_notes(midi_path: str) -> dict`
  - `GET /touch/api/song_notes?song=<archivo .mid relativo a Songs/>` devuelve 200 con `{"success": true, "song": str, "tempo_us": int, "ticks_per_beat": int, "time_signature": [num, den], "key_sig": str|null, "duration": float, "notes": [...]}`.
  - Cada nota es `{"t": float, "d": float, "n": int, "h": "R"|"L"|null, "i": int}`:
    - `t`: inicio en segundos al tempo nativo, igual que `notes_time`;
    - `d`: duración en segundos;
    - `n`: número MIDI;
    - `h`: `"R"` para el canal 1, `"L"` para el canal 2 y `null` para el resto;
    - `i`: índice del `note_on` dentro de la lista de mensajes no-meta, el mismo índice que `LearnMIDI.notes_time` y `current_idx`.
  - `notes` va ordenado por `(t, n)`.
  - Errores: 400 `invalid_song` (ruta fuera de `Songs/` o que no es `.mid`), 404 `not_found`.

- [ ] **Step 1: Write the failing tests** en `tests/test_song_notes.py`:
  - `test_indices_align_with_learnmidi`. Para cada `.mid` de `Songs/` (las 4 de ejemplo):
    - Reproduce el parseo de `LearnMIDI.load_midi` (`lib/learnmidi.py` ~206–300): remapeo `msg.channel = track_index + offset` (offset 1 si hay exactamente 2 pistas), `note_off` con velocidad 0, `merge_tracks`, y `notes_time` iterando `for msg in mid`. Construye la lista de no-meta.
    - Comprueba que para cada nota de `extract_notes`, `nonmeta[i]` es un `note_on` con `velocity > 0` y `note == n`, y que `abs(notes_time[i] - t) < 1e-6`.
    - Para no depender del motor, el test lleva su propia copia mínima de ese parseo, comentada con la línea del original.
  - `test_durations_positive`: todas las `d > 0`. Un `note_on` sin `note_off` dura hasta el final de la canción.
  - `test_hand_none_for_other_layouts`: un MIDI de 1 pista generado con mido en `tmp_path` da `h is None` en todas sus notas, y uno de 2 pistas da `R` y `L`.
  - `test_song_notes_route`: con `make_client`, GET con `song=<un ejemplo>` devuelve 200, `success` y `len(notes) > 0`, sin PIN.
  - `test_song_notes_unicode_name`: copiar un ejemplo a `tmp` como `Für Élise's.mid`, apuntar el directorio de canciones de la app al tmp (ver Step 3) y comprobar 200.
  - `test_song_notes_rejects_traversal`: `song=../config/settings.xml` y `song=/etc/passwd` devuelven 400 `invalid_song`; `song=nope.mid` devuelve 404.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_song_notes.py -v`. Expected: FAIL (el módulo no existe).

- [ ] **Step 3: Implement**
  - Crear `extract_notes` en `lib/song_notes.py`, sin importar `learnmidi` (evita hilos y LEDs).
  - Leer `time_signature` y `key_signature` del primer meta. Si no hay, `[4, 4]` y `null`.
  - En la ruta, el directorio de canciones es `current_app.config.get("PLV_SONGS_DIR", "Songs")`; el test lo cambia en la config. Contención con `os.path.realpath`, igual que el arreglo M6 de la Fase 1 en `download_song`.
  - Cachear el resultado en memoria por `(ruta, mtime)` con un dict acotado a 8 entradas.
  - Si el guard de la Fase 1 cubre `/touch/api/*` GET, añadir la ruta a la lista abierta y al test de listas exactas.

- [ ] **Step 4: Run** `.venv/bin/pytest -q`. Expected: todo PASS.

- [ ] **Step 5: Commit**: `git commit -m "Song notes extractor aligned with learning engine indices"`.

---

### Task 2: Estado de práctica y puntuación solo propia

**Files:**
- Modify: `webinterface/views_touch.py`, `webinterface/views_api.py` (solo `update_highscore`) y `webinterface/admin_guard.py` si hace falta
- Test: `tests/test_practice_state.py`

**Interfaces:**
- Consumes: `app_state.learning` (un `LearnMIDI` o el stub del harness).
- Produces: `GET /touch/api/practice/state` devuelve 200 con:
  ```
  {"success": true, "song": str|null, "loading": int, "running": bool,
   "idx": int, "pos": float, "tempo": int, "practice": int, "hands": int,
   "start_idx": int, "end_idx": int, "score": int, "combo": int, "multiplier": int,
   "mistakes": [float,...], "hand_colors": {"R": [r,g,b], "L": [r,g,b]}, "server_time": float}
  ```
  - `running` es `learning.t is not None and learning.t.is_alive() and learning.is_started_midi`.
  - `pos` es `notes_time[min(idx, len-1)]`, o `0.0` si está vacío.
  - `start_idx` y `end_idx` se calculan en índices de `notes_time` a partir de los porcentajes: contar los no-meta de `song_tracks[:int(p*len/100)]`.
  - `mistakes` son los últimos 50 `midi_time` de `right_hand_mistakes + left_hand_mistakes`, ordenados.
  - `server_time` es `time.time()`.
  - Lee los atributos con `getattr(..., default)`. No toma locks ni escribe nada.

- [ ] **Step 1: Write the failing tests**:
  - `test_state_idle`: con el stub del harness (ampliar `tests/touch_harness.py` con un objeto `learning` de `SimpleNamespace` con los atributos de arriba), `loading = 0` y `running = false`.
  - `test_state_running_fields`: un stub con `notes_time = [0.0, 0.5, 1.0]`, `current_idx = 1`, un hilo vivo falso (objeto con `is_alive() -> True`) e `is_started_midi = True` da `pos = 0.5`, `running = true`, y `score`, `combo` y `multiplier` del `score_manager` del stub.
  - `test_state_reports_error`: con `loading = 5` el JSON da `loading = 5` y no se cuelga.
  - `test_state_open_without_pin`: sin sesión de admin devuelve 200.
  - `test_update_highscore_own_profile_only`:
    - `POST /api/update_highscore` con `profile_id` distinto del actual y sin admin da 403 `{"success": false, "error": "not_current_profile"}`;
    - con el `profile_id` actual, 200;
    - con admin, cualquier perfil.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_practice_state.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement** la ruta y el cambio en `update_highscore`. El cambio son unas 4 líneas al principio de la función: si `profile_id != app_state.current_profile_id` y no `app_state.admin_auth.is_admin(session)`, devolver 403.

- [ ] **Step 4: Run** `.venv/bin/pytest -q`. Expected: PASS.

- [ ] **Step 5: Commit**: `git commit -m "Practice state endpoint; highscores only for current profile"`.

---

### Task 3: Catálogo de canciones (datos y pantalla)

**Files:**
- Create: `lib/song_catalog.py`, `webinterface/templates/touch/catalog.html` y `webinterface/static/touch/catalog.js` (o una sección en `touch.js`)
- Modify: `webinterface/views_touch.py` (ruta y redirección tras elegir usuario), `webinterface/static/touch/touch.css` y `Docs/modo_tactil.md`
- Test: `tests/test_song_catalog.py`

**Interfaces:**
- Produces:
  - `load_catalog(songs_dir: str) -> list[dict]`. Cada entrada tiene:
    ```
    {"file", "title", "composer", "genre", "level", "hands", "duration", "section", "lesson", "source", "license"}
    ```
    - `genre` es uno de `"Tradicional e infantil"`, `"Clásica"`, `"Dibujos y películas"`, `"Actualidad y pop"` o `"Sin clasificar"`;
    - `level` es un entero 1–5 o `None`;
    - `hands` es 1, 2 o `None`;
    - `section` es `"curso"` o `"repertorio"`;
    - `lesson` es un entero o `None`.
  - `GET /touch/api/songs` (perfil actual obligatorio; si no, 400 `no_profile`) devuelve `{"success": true, "songs": [ {...entrada, "favorite": bool, "best": int|null} ]}`, ordenado por `section`, `lesson`, `level`, `title`.
  - Página `GET /touch/canciones` sin perfil redirige a `/touch`.
  - Elegir usuario en el selector lleva ahora a `/touch/canciones`, no a «Mi perfil». «Mi perfil» se abre desde la cabecera del catálogo (avatar).
- `Songs/catalog.json`:
  - Formato: `{"version": 1, "songs": [ {"file": "...mid", ...campos opcionales} ]}`.
  - Una entrada cuyo `file` no existe se ignora.
  - Un `.mid` sin entrada aparece con `title` = nombre sin extensión (sin `_` y con espacios), `genre` «Sin clasificar», `section` «repertorio» y el resto `None`.
  - Se ignoran los archivos con `_#` (como `ensure_song_entries`).
  - Un JSON roto o un valor inválido en un campo (p. ej. `level: 9`) no rompen nada: se registra un aviso en el log y ese campo queda en `None`.

- [ ] **Step 1: Write the failing tests**:
  - `test_catalog_without_file_lists_mids`.
  - `test_catalog_merges_metadata`.
  - `test_songs_skips_missing_catalog_files`.
  - `test_catalog_invalid_values_become_none`.
  - `test_catalog_broken_json_falls_back`.
  - `test_songs_route_marks_favorites_and_best`: con perfil seleccionado, `set_favorite` y `update_highscore`.
  - `test_songs_route_needs_profile`.
  - `test_select_redirect_target_is_catalog`: la respuesta o la plantilla del selector apunta a `/touch/canciones`. Adaptar el test de la Fase 1 que esperaba `/touch/perfil`.
  - `test_catalog_page_escapes_titles`: un título hostil en `catalog.json` no aparece sin escapar. El título se pinta con `x-text`, así que hay que comprobar que la plantilla no lo mete en el HTML.

- [ ] **Step 2: Run**. Expected: FAIL.

- [ ] **Step 3: Implement** según la pantalla [2] de la spec:
  - **Cabecera:** avatar y «Canciones de <nombre>», que abre «Mi perfil», y el botón «Cambiar usuario».
  - **Pestañas:** «Mis favoritas», «Todas» y «Curso». «Curso» solo aparece si hay entradas con `section == "curso"`. El catálogo abre en «Mis favoritas» si el usuario tiene alguna; si no, en «Todas».
  - **Filtros en chips:** género, nivel (1–5, como estrellas) y manos (una o dos).
  - **Búsqueda:** «Buscar…» con el teclado en pantalla de la Fase 1. Filtra en cliente por título y compositor, sin distinguir mayúsculas ni acentos.
  - **Tarjetas:** cuadrícula de 2 columnas, altura ≥ 88 px. Cada tarjeta muestra:
    - el título y el compositor;
    - el nivel y el icono de manos;
    - «N puntos» o «— sin jugar»;
    - el ♥/♡ (botón propio ≥ 64 px que llama a `me/favorites` sin abrir la canción).
  - **Abrir canción:** tocar la tarjeta lleva a `/touch/practica?song=<encodeURIComponent(file)>`.
  - **Desplazamiento:** con el dedo (`overflow-y: auto`, `-webkit-overflow-scrolling`), sin paginar. Hasta 300 tarjetas sin animaciones caras: nada de `box-shadow` animado ni de filtros.
  - **Lista vacía:** cada filtro tiene un mensaje propio, p. ej. «Aún no tienes favoritas. Toca ♡ en una canción.».
  - **Documentación:** documentar el formato de `catalog.json` en `Docs/modo_tactil.md`.

- [ ] **Step 4: Run** `.venv/bin/pytest -q`. Expected: PASS.

- [ ] **Step 5: Commit**.

---

### Task 4: Renderizador de pentagrama y banco de rendimiento

**Files:**
- Create: `webinterface/static/touch/staff.js`, `webinterface/templates/touch/banco.html`, `tests/js/staff.test.mjs` y `tests/test_js_units.py`
- Modify: `webinterface/views_touch.py` (ruta `/touch/banco`, siempre disponible: solo lectura)

**Interfaces:**
- `staff.js` es un script clásico que define `window.PLVStaff`. Además termina con `if (typeof module !== "undefined") module.exports = PLVStaff;`, para que el `.mjs` lo cargue con `createRequire`. Expone:
  - `quantize(dSec, beatSec) -> {value: "w"|"h"|"q"|"8"|"16", dots: 0|1}`. Elige la figura (redonda, blanca, negra, corchea o semicorchea, con o sin puntillo) más cercana a `d/beat`. Si `d/beat` es menor que 0.25, devuelve `"16"`.
  - `staffPos(midi, clef, keySig) -> {step: int, accidental: ""|"#"|"b"}`:
    - `step` es la posición diatónica relativa a la línea inferior de su pentagrama: Mi4 en clave de sol es 0, Sol2 en clave de fa es 0, y cada línea o espacio suma 1.
    - Para las teclas negras se usan sostenidos, salvo si `keySig` es una tonalidad de bemoles (`F`, `Bb`, `Eb`, `Ab`, `Db`, `Gb`, `Dm`, `Gm`, `Cm`, `Fm`, `Bbm`, `Ebm`), en cuyo caso se usan bemoles.
    - Las alteraciones ya incluidas en la armadura no se dibujan.
  - `clefFor(note) -> "treble"|"bass"`: `h == "R"` da clave de sol y `h == "L"` clave de fa. Si `h` es `null`, la nota va a la clave de sol si `n >= 60` y a la de fa si no.
  - `noteName(midi, accidental) -> "Do"|"Do#"|"Reb"|...`, en español.
  - `layout(notes, opts) -> {width, items: [...], bars: [x...]}`:
    - `x = leadIn + t * pxPerSec`; por defecto `pxPerSec = 160` y `leadIn = 400`.
    - Cada item es `{x, y, clef, value, dots, accidental, ledger: [y...], stemUp, name, i, h}`.
    - Las barras de compás salen de `time_signature` y `tempo_us`.
  - `buildStrip(container, layoutResult, opts)`:
    - crea `<svg>` hijos de ancho ≤ 4096 px colocados en `left: k*4096px`;
    - dibuja las 5+5 líneas, las claves (glifos dibujados con `path`, sin fuentes externas), las barras, las cabezas (elipses), las plicas, los corchetes de corchea y semicorchea (sin barras de unión), los puntillos, las alteraciones, las líneas adicionales y el nombre dentro de la cabeza cuando `opts.names`;
    - cada cabeza recibe `data-i` y una clase `h-R` / `h-L` / `h-N`;
    - devuelve `{noteEls: Map<i, Element[]>}`.
- Ruta `GET /touch/banco?song=<file>&secs=60`: la página carga `song_notes`, llama a `buildStrip` y desplaza la tira a velocidad constante. Muestra fps, la media y el percentil 5, el tiempo de construcción en ms y el número de notas. Así Toni puede medir en la Pi.

- [ ] **Step 1: Write failing JS tests** en `tests/js/staff.test.mjs`:
  - `quantize(0.5, 0.5).value === "q"`, `quantize(1.5, 0.5)` da `{value: "h", dots: 1}` y `quantize(0.1, 0.5).value === "16"`.
  - `staffPos(64, "treble", null).step === 0` (Mi4) y `staffPos(77, "treble", null).step === 8` (Fa5, línea superior).
  - `staffPos(43, "bass", null).step === 0` (Sol2) y `staffPos(57, "bass", null).step === 8` (La3).
  - `staffPos(61, "treble", null).accidental === "#"`, `staffPos(61, "treble", "F").accidental === "b"` y `staffPos(66, "treble", "G").accidental === ""`.
  - `noteName(60, "") === "Do"` y `noteName(61, "#") === "Do#"`.
  - En `layout`, `x` crece con `t` y el ancho cubre la última nota más `leadIn`.

  En `tests/test_js_units.py`, `test_staff_js` ejecuta `node --test tests/js/` y, si no hay `node`, `pytest.skip("node no instalado")`.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_js_units.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement** `staff.js` y la página del banco.

- [ ] **Step 4: Run** `.venv/bin/pytest -q`. Expected: PASS.

  Comprobación manual del controlador:
  - Abrir `/touch/banco?song=Ludwig van Beethoven - Fur Elise.mid` a 800×480, con la CPU ×4 más lenta si la herramienta lo permite. Anotar fps media y percentil 5 en el informe.
  - Criterio en el Mac sin estrangular: media ≥ 55 fps.
  - La medida en la Pi real queda para Toni, con instrucciones en `Docs/modo_tactil.md`.

- [ ] **Step 5: Commit**.

---

### Task 5: Pantalla de práctica (controles)

**Files:**
- Create: `webinterface/templates/touch/practice.html` y `webinterface/static/touch/practice.js`
- Modify: `webinterface/views_touch.py` (página `/touch/practica`), `lib/profile_manager.py` (`note_names`), la ruta `me/prefs`, `touch.css` y `profile.html` (interruptor «Nombres de notas»)
- Test: `tests/test_practice_page.py` y una ampliación de `tests/test_profile_prefs.py`

**Interfaces:**
- Consumes: `/touch/api/song_notes` (Tarea 1), `/touch/api/practice/state` (Tarea 2), `staff.js` (Tarea 4), y `/api/change_setting` con los nombres exactos:
  - `learning_load_song` (value = archivo), `start_learning_song`, `stop_learning_song`;
  - `change_practice`, `change_hands`, `change_mute_hand`, `change_tempo` (10–200);
  - `learning_start_point`, `learning_end_point` (0–100), `set_current_time_as_start_point`, `set_current_time_as_end_point`;
  - `change_learning_loop` (`'true'`/`'false'`), `change_wrong_notes` (0/1), `change_future_notes` (0/1);
  - `number_of_mistakes`.

  Y `/api/get_learning_status` para los valores iniciales.
- Produces:
  - `ProfileManager.get_prefs` devuelve también `"note_names": bool`, `True` por defecto.
  - `set_prefs(profile_id, note_names=...)`.
  - La migración añade `note_names INTEGER NOT NULL DEFAULT 1` a `profile_prefs`.
  - `POST /touch/api/me/prefs` acepta `{"note_names": bool}`. Un valor que no sea bool da 400 `bad_request`.
- Página `GET /touch/practica?song=<file>`:
  - sin perfil, redirige a `/touch`;
  - con un `song` inválido o inexistente, redirige a `/touch/canciones` con el aviso «No encuentro esa canción».

- [ ] **Step 1: Write failing tests**:
  - `test_note_names_default_true_and_migration`.
  - `test_set_note_names`.
  - `test_prefs_rejects_non_bool_note_names`.
  - `test_practice_page_requires_profile`.
  - `test_practice_page_unicode`: `song=Für Élise.mid` codificado en la URL da 200 con un tmp en `PLV_SONGS_DIR`.
  - `test_practice_page_rejects_bad_song`: `../x` redirige.
  - `test_practice_page_has_stop_on_leave`: el HTML o el JS incluye un manejador `pagehide` que manda `stop_learning_song` con `navigator.sendBeacon` o `fetch(..., {keepalive: true})`.
  - `test_practice_uses_only_open_settings`: extraer con una regex todos los `setting_name` que aparecen en `practice.js` y comprobar que todos están en `OPEN_SETTINGS` del guard.

- [ ] **Step 2: Run**. Expected: FAIL.

- [ ] **Step 3: Implement** la pantalla [3] de la spec, en modo «preparación»:
  - **Cabecera:** título de la canción y «← Canciones».
  - **Mano:** «Derecha», «Izquierda», «Ambas» (`change_hands` 1/2/0).
  - **Modo:** «Esperar mis notas» y «Seguir el ritmo» (`change_practice` 0/1). «Escuchar» (2) va como tercer botón.
  - **Velocidad:** «−» y «+» en pasos de 10, entre 10 y 200, con el «70 %» visible.
  - **Tramo:**
    - «Marcar inicio» y «Marcar fin» usan `set_current_time_as_*`; solo se activan si ya ha sonado algo.
    - «Toda la canción» pone `learning_start_point` a 0 y `learning_end_point` a 100.
    - «Bucle» es un interruptor.
  - **Ayudas:** «Notas falladas», «Notas siguientes» y «Nombres de notas». Este último guarda en `me/prefs`.
  - **Arranque:** el botón grande «▶ EMPEZAR».
  - **Carga:** al entrar, llamar a `learning_load_song` y sondear `practice/state` cada 250 ms hasta `loading == 4`, con el texto «Preparando la canción…». Con `loading == 5`, mostrar «No se pudo cargar la canción» y el botón «Volver».
  - **Valores iniciales:** leerlos de `get_learning_status` después de cargar, porque son por usuario y canción.
  - **Salida:** «← Canciones», «Cambiar usuario» y `pagehide` llaman a `stop_learning_song` si `running`.
  - **Pinta:** todo con el tema del usuario. Cabe en 800×480 sin desplazamiento, salvo la zona de ayudas, que puede plegarse en «Más opciones».

- [ ] **Step 4: Run** `.venv/bin/pytest -q`. Expected: PASS.

- [ ] **Step 5: Commit**.

---

### Task 6: Partitura en vivo, efectos y resumen

**Files:**
- Modify: `webinterface/static/touch/practice.js`, `webinterface/templates/touch/practice.html` y `touch.css`
- Test: `tests/js/practice_sync.test.mjs`; `practice.js` exporta sus funciones puras igual que `staff.js`

**Interfaces:**
- Consumes: Tareas 1, 2, 4 y 5.
- Funciones puras exportadas en `PLVPractice`:
  - `predictPos(state, nowMs, notes) -> float`, con `state = {pos, tempo, practice, running, receivedAtMs, idx}`:
    - Si no está `running`, devuelve `pos`.
    - Si no, devuelve `pos + (nowMs - receivedAtMs)/1000 * tempo/100`.
    - En `practice == 0` lo limita a la `t` de la primera nota con `i >= idx` y `t > pos`, para quedarse parado esperando la nota. En 1 y 2 no hay límite.
  - `smooth(displayed, target, dtMs) -> float`: acercamiento exponencial con constante de 120 ms. Si `|target - displayed| > 2 s`, salta directamente.
  - `judgeHit(scoreDelta) -> "perfect"|"almost"|null`: `>= 180` es «perfect», `> 0` es «almost» y en otro caso `null`. Usa la base de 200 puntos de `ScoreManager`.
  - `stars(hits, misses) -> 1|2|3`: con precisión `hits/(hits+misses)`, `>= 0.95` da 3, `>= 0.8` da 2 y el resto 1. Con 0 notas, 1.
  - `expectedKeys(notes, idx, hands) -> Set<int>`: las notas con `i` en el siguiente grupo de inicio (misma `t` ± 0.03 s) desde `idx`, filtradas por mano (`hands` 0/1/2).
- Comportamiento (pantalla de juego, al pulsar EMPEZAR):
  - **Disposición:** la preparación se pliega. Quedan ~60 % pentagrama (tira de la Tarea 4, línea de lectura fija al 30 % del ancho), ~25 % mini-teclado de 88 teclas y ~15 % barra con «■ Parar», «−/+ velocidad», progreso, puntuación y combo.
  - **Mini-teclado:**
    - Las teclas en `expectedKeys` se iluminan con el color de su mano.
    - Si `show_future_notes` está activo, el grupo siguiente también, con un 40 % de opacidad.
    - Hace auto-zoom al rango de la canción, con 2 octavas mínimo, si las 88 teclas no caben en anchos ≥ 9 px.
  - **Bucle de dibujo:**
    - Sondeo de `practice/state` cada 100 ms.
    - En cada `requestAnimationFrame`: `displayed = smooth(displayed, predictPos(...))` y `strip.style.transform = translateX(-(leadIn + displayed*pxPerSec - lineX)px)`.
    - Solo `transform`; ningún otro estilo por fotograma.
  - **Colores de las notas:**
    - Al cruzar la línea, una nota de `i < idx` pasa a la clase `ok` (verde) en modo 0, o `past` (gris) en los modos 1 y 2.
    - Cada `mistakes[]` nuevo pinta un marcador rojo «✕» en la tira, en `x(t)` y a la altura de la línea central.
    - Las notas del siguiente grupo llevan la clase `next` (halo).
    - Las clases se cambian solo cuando cambia `idx`, nunca por fotograma.
  - **Efectos en `<canvas>` encima:**
    - En cada `scoreDelta > 0`: destello en la línea y 12 partículas de 400 ms.
    - Mensaje «¡Perfecto!» o «¡Casi!» de 600 ms.
    - El combo se muestra si es ≥ 5.
    - Límite: ≤ 60 partículas vivas.
  - **Fin:** cuando `running` pasa de true a false sin pulsar «Parar» (la canción terminó), sale el resumen:
    - estrellas (`stars`), puntuación y «¡Nuevo récord!» si superó la mejor;
    - los botones «Otra vez», «Elegir otra» y «Ver mis fallos» (vuelve a la tira desde el principio, con los ✕).
    - `hits` son las notas con `i` entre `start_idx` y `end_idx` en modo 0. `misses` es `mistakes.length`.
  - **Parar:** «■ Parar» llama a `stop_learning_song` y vuelve a preparación sin resumen.

- [ ] **Step 1: Write failing JS tests** de `predictPos`, `smooth`, `judgeHit`, `stars` y `expectedKeys` con los valores de arriba:
  - En modo 0, con `idx` en una nota de `t = 2.0` y `pos = 1.5`, a los 5 s sigue en 2.0.
  - En modo 1, con `tempo = 50`, avanza 0.5 s por segundo.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_js_units.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement**.

- [ ] **Step 4: Run** `.venv/bin/pytest -q`. Expected: PASS.

  Comprobación manual del controlador a 800×480 en el Mac. No hay piano, así que se usa `change_practice` 2 («Escuchar»), con el que el motor avanza solo:
  - la tira se mueve con fluidez, sin saltos;
  - el mini-teclado sigue a la música;
  - «Parar» funciona y los LED quedan apagados, viendo `/ledemu` si hace falta;
  - salir con «← Canciones» a mitad de la canción también para el motor;
  - el resumen aparece al terminar una canción corta. Para eso, `learning_start_point` 90 y `end_point` 100.

- [ ] **Step 5: Commit**.

---

### Task 7: Documentación y prueba en la Pi

**Files:**
- Modify: `Docs/modo_tactil.md`

- [ ] **Step 1:** Añadir las secciones:
  - **«Catálogo»:** formato de `catalog.json`, con un ejemplo de 2 entradas.
  - **«Practicar»:** qué hace cada botón.
  - **«Prueba de fluidez en la Pi»:** abrir `http://localhost/touch/banco?song=...` en la pantalla de la Pi. Si la media es < 30 fps, apuntar el número y pasárselo a Claude. Las palancas preparadas son bajar `pxPerSec` y quitar los nombres de nota.
- [ ] **Step 2: Commit**.

---

## Notas para quien ejecute

- Rama: `feature/modo-tactil`, a continuación de la Fase 1 (f90e817).
- No hay piano en el Mac. Para que el motor avance solo se usa el modo «Escuchar» (`practice` 2). El modo «Esperar» se prueba con los tests de `predictPos` y, más adelante, en la Pi.
- La sincronización se hace por sondeo HTTP de 100 ms, no por el WebSocket `/learning`. Ese canal es una lista compartida que consume un único cliente, y competiría con la web antigua. La interpolación del cliente da la fluidez.
