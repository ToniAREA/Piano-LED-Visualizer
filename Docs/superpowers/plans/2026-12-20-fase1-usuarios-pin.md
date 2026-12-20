# Fase 1 — Usuarios, PIN de administrador, temas, avatares y favoritas — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pantalla táctil de inicio (800×480) con selector de usuarios estilo Netflix, «Mi perfil» (tema y avatar), gestión de usuarios protegida por PIN, y un guardián de PIN en el servidor que protege toda la API (también la web antigua). Incluye la parte de servidor de las favoritas, que usará la Fase 2.

**Architecture:** Módulos nuevos (`lib/admin_auth.py`, `webinterface/admin_guard.py`, `webinterface/views_touch.py`, plantillas en `templates/touch/`, estáticos en `static/touch/`) y cambios mínimos y aditivos en archivos del original (`lib/profile_manager.py`, `lib/log_setup.py`, `webinterface/__init__.py`, `templates/index.html`). Sesión de administración con la cookie de sesión de Flask; el PIN se guarda como hash en `data/`.

**Tech Stack:** Python 3.13, Flask 3.1, SQLite, Jinja2, Alpine.js y Tailwind ya incluidos en `webinterface/static`, pytest (ejecuta también los unittest existentes).

**Spec:** `docs/superpowers/specs/2026-12-20-modo-tactil-aprendizaje-design.md` (§2 objetivos 1–3 y 4b, §7.1 pantallas 1 y 4, §7.2, §7.3, §7.5).

**Fuera de esta fase** (planes posteriores): Fase 2, catálogo, favoritas en pantalla y práctica táctil. Fase 3, ajustes de adulto (colores de manos, canciones, reiniciar). Fase 4, biblioteca MIDI y curso de lecciones. Fase 5, quiosco en la Pi y despliegue.

## Global Constraints

- PIN numérico de **4 a 8 dígitos**, guardado como hash (`werkzeug.security.generate_password_hash`), nunca en claro.
- Sesión de administración: caduca tras **10 minutos** sin peticiones de administrador, o al pulsar «Salir de administración».
- **5** PIN erróneos seguidos provocan un bloqueo de **60 s**.
- Sin PIN configurado, todas las acciones de adulto se rechazan con `pin_not_set`. Nunca queda el aparato sin proteger.
- La comprobación del PIN es del servidor. La interfaz solo la refleja.
- Respuesta de rechazo: HTTP 403 con JSON `{"success": false, "error": "admin_required"}` o `{"success": false, "error": "pin_not_set"}`.
- 6 temas con ids exactos: `noche`, `oceano`, `bosque`, `atardecer`, `caramelo`, `clasico`. Tema por defecto del selector: `noche`.
- 20 avatares con ids exactos: `gato-piano`, `perro-trompeta`, `buho-violin`, `oso-tambor`, `zorro-guitarra`, `pinguino-saxo`, `conejo-flauta`, `rana-maracas`, `leon-batuta`, `elefante-tuba`, `panda-xilofono`, `pulpo-bateria`, `corchea`, `clave-sol`, `metronomo`, `auriculares`, `teclado`, `microfono`, `estrella-musical`, `cohete-notas`.
- Pantalla objetivo: **800×480**, botones táctiles de al menos **64 px** de lado. Textos en español.
- MIT: no se tocan los avisos de copyright existentes.
- `data/` está en `.gitignore` y la rutina de actualización no lo borra. Todo el estado nuevo va ahí.

## Review Focus

1. **Llamadas antiguas que se quedan fuera por error**: la práctica desde la web antigua y las acciones de aprendizaje deben seguir funcionando sin PIN. Lo cubre el test `test_open_learning_settings_pass_without_pin` (Tarea 3).
2. **Tocar la API directamente, sin interfaz** (un niño con la tablet): `GET /api/change_setting?setting_name=led_color…`, `POST /upload` o `POST /api/delete_profile` sin sesión deben dar 403. Lo cubre `test_admin_routes_blocked_without_session` (Tarea 3).
3. **Borrar el usuario actual o el último usuario**: al borrar el actual, `current_profile_id` pasa a `None` y la pantalla vuelve al selector. Borrar el último usuario deja el selector solo con «+ Nuevo». Lo cubre `test_delete_current_profile_clears_selection` (Tarea 4).
4. **Nombres raros**: vacíos, con solo espacios, duplicados sin distinguir mayúsculas, de más de 20 caracteres o con HTML. Deben rechazarse o escaparse, nunca romper la pantalla. Lo cubren `test_create_profile_validates_name` (Tarea 4) y el escapado por defecto de Jinja y de `textContent` (Tarea 6).
5. **Reinicio del servidor a mitad de sesión de adulto**: la clave secreta persiste en `data/`, así que la sesión sobrevive mientras no caduque. Si el archivo de clave no existe, se crea. Lo cubre `test_secret_key_persists` (Tarea 2).

---

### Task 1: Entorno de desarrollo en el Mac y arnés de tests

**Files:**
- Modify: `lib/log_setup.py:13`
- Create: `requirements-dev.txt`, `tests/touch_harness.py`, `.claude/launch.json`
- Test: `tests/test_touch_harness.py`

**Interfaces:**
- Produces: `tests/touch_harness.make_client(tmp_path: str) -> tuple[FlaskClient, AppState]`. Configura `app_state.menu` (un stub con `last_activity` y `is_idle_animation_running`), `app_state.profile_manager = ProfileManager(db_path=f"{tmp_path}/profiles.db", songs_dir=f"{tmp_path}/Songs")`, `app_state.admin_auth = AdminAuth(data_dir=tmp_path)` (a partir de la Tarea 2; antes de eso, sin `admin_auth`) y `app_state.current_profile_id = None`.

- [ ] **Step 1:** En `lib/log_setup.py`, la ruta del log pasa a ser `os.environ.get("PLV_LOG_FILE")` o `/home/Piano-LED-Visualizer/visualizer.log`. Si la carpeta de esa ruta no existe, se usa `<raíz del proyecto>/visualizer.log`, que ya está en `.gitignore`.
- [ ] **Step 2:** `requirements-dev.txt` con: `Flask~=3.1.3`, `waitress~=3.0.1`, `websockets~=11.0.3`, `mido~=1.3.0`, `python-rtmidi`, `psutil`, `webcolors~=1.13`, `pillow`, `numpy`, `pytest`. Entorno: `uv venv --python 3.13 .venv && uv pip install --python .venv/bin/python -r requirements-dev.txt`.
- [ ] **Step 3:** Escribe `tests/test_touch_harness.py::test_client_serves_profiles`: `make_client(tmp)` y luego `GET /api/get_profiles` devuelve 200 con `{"profiles": []}`.
- [ ] **Step 4:** Implementa `make_client`. Antes de importar `webinterface`, añade la raíz del proyecto a `sys.path`.
- [ ] **Step 5:** Ejecuta `.venv/bin/pytest tests/test_touch_harness.py -v`. Resultado esperado: PASS. Ejecuta también `.venv/bin/pytest tests -q`. Resultado esperado: los tests existentes pasan igual que antes del cambio. Si alguno ya fallaba antes, anótalo y no lo arregles.
- [ ] **Step 6:** `.claude/launch.json` con la configuración `plv-dev`: `.venv/bin/python visualizer.py --port 5001`, con `port: 5001`. Arranca y comprueba que `http://localhost:5001/api/get_profiles` responde.
- [ ] **Step 7:** Commit: `git add lib/log_setup.py requirements-dev.txt tests/touch_harness.py tests/test_touch_harness.py .claude/launch.json && git commit -m "Dev environment on macOS and Flask test harness"`

### Task 2: `AdminAuth`: PIN, bloqueo y sesión de administración

**Files:**
- Create: `lib/admin_auth.py`
- Modify: `webinterface/__init__.py` (clave secreta e instancia de `AdminAuth` en `app_state`)
- Test: `tests/test_admin_auth.py`

**Interfaces:**
- Produces, en `lib/admin_auth.py`:
  - `class AdminAuth(data_dir: str, clock: Callable[[], float] = time.time)`
  - `is_pin_set() -> bool`
  - `set_pin(new_pin: str, current_pin: str | None = None) -> None`: lanza `ValueError("invalid_pin")` si no son 4–8 dígitos, y `PermissionError("wrong_pin")` si ya hay PIN y `current_pin` no coincide.
  - `check_pin(pin: str) -> bool`: cuenta los fallos. Con 5 seguidos, bloquea 60 s y durante el bloqueo lanza `PermissionError("locked")`.
  - `login(session, pin) -> bool`: pone `session["admin_until"] = clock() + 600`.
  - `is_admin(session) -> bool`: verdadero si `admin_until > clock()`. Si lo es, renueva el plazo a `clock() + 600`.
  - `logout(session) -> None`
  - El archivo es `data_dir/admin.json` con `{"pin_hash": ...}`.
- Produces, en `webinterface/__init__.py`: `webinterface.secret_key` leída de `data/secret_key`. Si no existe, se crea con `os.urandom(32)`. `app_state.admin_auth = AdminAuth(<raíz>/data)`.

- [ ] **Step 1:** Escribe los tests, usando un reloj falso (`clock`):
  - `test_pin_not_set_initially`
  - `test_set_pin_rejects_non_digits_and_length`: `"12a4"`, `"123"` y `"123456789"` lanzan `ValueError`.
  - `test_change_pin_requires_current`
  - `test_pin_stored_hashed`: el texto de `admin.json` no contiene el PIN.
  - `test_lockout_after_five_failures`: el 6.º intento lanza `locked`, y a los 61 s se vuelve a aceptar.
  - `test_session_expires_after_10_min_idle`: con `is_admin` a los 599 s es verdadero (y renueva); 601 s después de la última petición es falso.
  - `test_secret_key_persists`: dos lecturas devuelven la misma clave.
- [ ] **Step 2:** Ejecuta `.venv/bin/pytest tests/test_admin_auth.py -v`. Resultado esperado: FAIL, porque el módulo no existe.
- [ ] **Step 3:** Implementa `AdminAuth` y `load_or_create_secret_key(path: str) -> bytes`, ambos en `lib/admin_auth.py`. El estado del bloqueo se guarda en memoria.
- [ ] **Step 4:** Engancha la clave y la instancia en `webinterface/__init__.py`, junto a la creación de `ProfileManager`. Actualiza `make_client` para que use `AdminAuth(data_dir=tmp_path)`.
- [ ] **Step 5:** Ejecuta `.venv/bin/pytest tests/test_admin_auth.py -v`. Resultado esperado: PASS.
- [ ] **Step 6:** Commit con el mensaje `"Admin PIN with hashed storage, lockout and idle-expiring session"`.

### Task 3: Guardián de la API (protege también la web antigua)

**Files:**
- Create: `webinterface/admin_guard.py`
- Modify: `webinterface/__init__.py`. Al final, junto a `from webinterface import views, views_api`, añade `admin_guard`.
- Test: `tests/test_admin_guard.py`

**Interfaces:**
- Consumes: `app_state.admin_auth` (Tarea 2).
- Produces: `OPEN_SETTINGS: frozenset[str]`, `OPEN_ROUTES: frozenset[tuple[str, str]]` (método y ruta), y un `before_request` que solo actúa sobre rutas que empiezan por `/api/`, más `POST /upload` y `/touch/api/admin/*` (excepto `login`, `status` y `first_pin`).

Reglas (lista cerrada; todo lo que no esté aquí exige administrador):
- `OPEN_SETTINGS` (para `/api/change_setting`, según `request.args["setting_name"]`): `learning_load_song`, `start_learning_song`, `stop_learning_song`, `change_practice`, `change_tempo`, `change_hands`, `change_mute_hand`, `learning_start_point`, `learning_end_point`, `set_current_time_as_start_point`, `set_current_time_as_end_point`, `change_wrong_notes`, `change_future_notes`, `change_learning_loop`, `number_of_mistakes`, `change_left_led_active`, `change_right_led_active`, `start_midi_play`, `stop_midi_play`, `songs_per_page`, `sort_by`, `download_song`, `download_sheet_music`.
- `OPEN_ROUTES` con GET: `get_homepage_data`, `get_led_power`, `get_system_time`, `get_settings`, `get_learning_status`, `get_songs`, `get_song_list_setting`, `get_profiles`, `get_highscores`, `get_current_profile`, `get_recording_status`, `get_colormap_gradients`, `get_local_address`, `get_sequences`, `get_steps_list`, `get_sequence_setting`, `get_idle_animation_settings`, `get_timezones`, `get_ports`, `presets` y `get_practice_backup_list`, todas bajo `/api/`.
- `OPEN_ROUTES` con POST: `/api/set_current_profile`, `/api/update_highscore`, `/api/set_practice_active`, `/api/clear_websocket_midi_queue`, `/api/save_practice_backup` y `/api/get_practice_backup`.
- Sin PIN configurado, el error es `pin_not_set`. Con PIN y sin sesión, `admin_required`.

- [ ] **Step 1:** Escribe los tests:
  - `test_open_learning_settings_pass_without_pin`: para cada valor de `OPEN_SETTINGS`, el guardián no devuelve 403. Comprueba la decisión llamando a `admin_guard.is_request_allowed(method, path, args)` directamente, para no ejecutar la acción real.
  - `test_admin_routes_blocked_without_session`: `led_color`, `brightness`, `remove_song`, `connect_to_wifi`, `restart_rpi`, `update_rpi`, `POST /upload`, `POST /api/delete_profile`, `POST /api/create_profile` y `GET /api/start_animation` devuelven 403.
  - `test_pin_not_set_error`
  - `test_admin_session_allows`: tras `login`, `led_color` deja de ser 403.
  - `test_get_routes_open`
- [ ] **Step 2:** Ejecuta `.venv/bin/pytest tests/test_admin_guard.py -v`. Resultado esperado: FAIL.
- [ ] **Step 3:** Implementa `is_request_allowed(method: str, path: str, args: Mapping) -> bool` y el `before_request` que la usa junto con `app_state.admin_auth.is_admin(session)`.
- [ ] **Step 4:** Ejecuta `.venv/bin/pytest tests -q`. Resultado esperado: todo PASS.
- [ ] **Step 5:** Commit con el mensaje `"Server-side admin guard for the whole API with an explicit open allowlist"`.

### Task 4: Perfiles: preferencias, favoritas y validación de nombres

**Files:**
- Modify: `lib/profile_manager.py`. Solo métodos y tablas nuevas. Lo existente no cambia, salvo `create_profile`, que asigna preferencias.
- Test: `tests/test_profile_prefs.py`

**Interfaces:**
- Produces, en `ProfileManager`:
  - Tabla `profile_prefs(profile_id INTEGER PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE, theme TEXT NOT NULL, avatar TEXT NOT NULL)`
  - Tabla `favorites(profile_id INTEGER REFERENCES profiles(id) ON DELETE CASCADE, song_name TEXT, UNIQUE(profile_id, song_name))`
  - `THEMES: tuple[str, ...]` y `AVATARS: tuple[str, ...]`, con los valores de Global Constraints.
  - `validate_name(name: str) -> str`: recorta espacios. Lanza `ValueError` con `"empty"`, `"too_long"` (más de 20 caracteres) o `"duplicate"` (sin distinguir mayúsculas).
  - `get_profiles_with_prefs() -> list[dict]`: `[{"id", "name", "theme", "avatar"}]`, ordenada por nombre.
  - `get_prefs(profile_id) -> dict` y `set_prefs(profile_id, theme=None, avatar=None) -> None`, que lanza `ValueError` si el id no es válido.
  - `rename_profile(profile_id, new_name) -> None`
  - `get_favorites(profile_id) -> list[str]` y `set_favorite(profile_id, song_name, is_fav: bool) -> None`
  - `create_profile` asigna el primer tema y el primer avatar que no use otro perfil (si todos están en uso, el primero) y usa `validate_name`.

- [ ] **Step 1:** Escribe los tests:
  - `test_create_assigns_unused_theme_and_avatar`: el primer perfil recibe `noche` y `gato-piano`; el segundo, `oceano` y `perro-trompeta`.
  - `test_create_profile_validates_name`: `""`, `"   "`, 21 caracteres y `"toni"` cuando ya existe `"Toni"` lanzan `ValueError`.
  - `test_set_prefs_rejects_unknown`
  - `test_favorites_toggle_and_isolated_per_profile`
  - `test_delete_cascades_prefs_and_favorites`
  - `test_existing_db_migrates`: con un `profiles.db` creado con el esquema antiguo (solo `profiles`), al abrirlo se crean las tablas nuevas y los perfiles existentes reciben preferencias.
- [ ] **Step 2:** Ejecuta `.venv/bin/pytest tests/test_profile_prefs.py -v`. Resultado esperado: FAIL.
- [ ] **Step 3:** Implementa. Las tablas se crean en `_init_db` y los perfiles que no tengan `profile_prefs` las reciben al iniciar.
- [ ] **Step 4:** Ejecuta `.venv/bin/pytest tests/test_profile_prefs.py -v`. Resultado esperado: PASS.
- [ ] **Step 5:** Commit con el mensaje `"Profile themes, avatars, favorites and name validation"`.

### Task 5: API táctil `/touch/api`

**Files:**
- Create: `webinterface/views_touch.py`, registrado igual que `views_api`.
- Test: `tests/test_touch_api.py`

**Interfaces:**
- Consumes: Tareas 2–4.
- Produces (JSON, siempre con `success`):
  - `GET /touch/api/profiles`: devuelve `profiles` (con `theme` y `avatar`) y `current_profile_id`.
  - `POST /touch/api/select {"profile_id"}`: abierta. Pone `app_state.current_profile_id`.
  - `POST /touch/api/me/prefs {"theme"?, "avatar"?}`: abierta, pero solo sobre el perfil actual. Sin perfil actual devuelve 400 `no_profile`.
  - `GET /touch/api/me/favorites` y `POST /touch/api/me/favorites {"song_name", "favorite": bool}`: abiertas, solo sobre el perfil actual.
  - `POST /touch/api/admin/profiles {"name"}`, `POST /touch/api/admin/profiles/<id>/rename {"name"}` y `POST /touch/api/admin/profiles/<id>/delete`: requieren administrador.
  - `GET /touch/api/admin/status`: devuelve `pin_set`, `is_admin` y `locked_seconds`.
  - `POST /touch/api/admin/login {"pin"}`: responde 401 `wrong_pin` o 429 `locked`.
  - `POST /touch/api/admin/logout`
  - `POST /touch/api/admin/first_pin {"pin"}`: solo funciona si no hay PIN; si ya lo hay, 403. Deja la sesión iniciada.
  - `POST /touch/api/admin/change_pin {"current", "new"}`: requiere administrador.
- Las rutas abiertas (`profiles`, `select`, `me/*`) quedan fuera del guardián porque no empiezan por `/api/` ni por `/touch/api/admin/`. Todo lo que va bajo `/touch/api/admin/` (menos `login`, `status` y `first_pin`) queda protegido por el prefijo. El test `test_create_profile_requires_admin` lo comprueba.

- [ ] **Step 1:** Escribe los tests:
  - `test_first_pin_then_create_and_delete_profile`
  - `test_create_profile_requires_admin`
  - `test_prefs_only_for_current_profile`
  - `test_delete_current_profile_clears_selection`
  - `test_login_wrong_pin_401_then_locked_429`
  - `test_first_pin_refused_when_set`
- [ ] **Step 2:** Ejecuta `.venv/bin/pytest tests/test_touch_api.py -v`. Resultado esperado: FAIL.
- [ ] **Step 3:** Implementa las rutas en `views_touch.py`.
- [ ] **Step 4:** Ejecuta `.venv/bin/pytest tests -q`. Resultado esperado: todo PASS.
- [ ] **Step 5:** Commit con el mensaje `"Touch JSON API for profiles, prefs, favorites and admin PIN"`.

### Task 6: Temas, avatares y pantallas táctiles

**Files:**
- Create:
  - `webinterface/static/touch/themes.css`: un bloque `[data-theme="<id>"]` por tema, con `--bg`, `--surface`, `--text`, `--text-muted`, `--accent` y `--on-accent`.
  - `webinterface/static/touch/avatars/<id>.svg`: 20 ilustraciones planas, `viewBox="0 0 128 128"`, sin texto, 2–4 colores cada una.
  - `webinterface/static/touch/touch.js`: componentes Alpine `pinPad` y `onScreenKeyboard`, y el cliente de la API.
  - `webinterface/templates/touch/base.html`, `picker.html`, `profile.html`, `admin_users.html` y `first_pin.html`.
- Modify: `webinterface/views_touch.py`, con las páginas `GET /touch` (o `first_pin` si no hay PIN), `GET /touch/perfil` y `GET /touch/admin/usuarios`.
- Test: `tests/test_touch_pages.py`

**Interfaces:**
- Consumes: la API de la Tarea 5.
- Diseño: el que fija el spec §7.1. La pantalla 1 es el selector: tarjetas de 120×120 con el avatar y el nombre debajo, una tarjeta «+ Nuevo» con candado y «Ajustes» abajo. El perfil muestra la cuadrícula de 6 temas (muestra de color con su nombre) y la de 20 avatares. El teclado numérico del PIN tiene teclas de 64 px. El teclado en pantalla es español, con mayúsculas, la ñ y los espacios. Todo cabe en 800×480 sin desplazamiento, salvo la cuadrícula de avatares.
- Contraste: el texto sobre `--bg` y sobre `--accent` debe ser al menos 4,5:1 en los 6 temas.

- [ ] **Step 1:** Escribe los tests:
  - `test_touch_redirects_to_first_pin_when_unset`
  - `test_picker_lists_profiles_escaped`: un nombre `<b>x</b>` aparece escapado.
  - `test_all_avatar_files_exist`: hay un SVG por cada id de `AVATARS`.
  - `test_themes_css_has_all_ids`
  - `test_theme_contrast`: un script lee `themes.css` y calcula el contraste de `--text`/`--bg` y de `--on-accent`/`--accent`, que debe ser ≥ 4,5.
- [ ] **Step 2:** Ejecuta `.venv/bin/pytest tests/test_touch_pages.py -v`. Resultado esperado: FAIL.
- [ ] **Step 3:** Implementa los temas y los 20 avatares. **Antes de seguir, enséñaselos a Toni en una hoja de muestra** (`/touch/dev/muestrario`, solo en modo desarrollo) y aplica sus cambios.
- [ ] **Step 4:** Implementa las plantillas y `touch.js`. Para los nombres en JavaScript usa `textContent`, nunca `innerHTML`.
- [ ] **Step 5:** Ejecuta `.venv/bin/pytest tests -q`. Resultado esperado: todo PASS.
- [ ] **Step 6:** Prueba manual en el navegador integrado a 800×480 (`plv-dev`):
  1. Primer PIN.
  2. Crear «Toni» y «Dani» con el teclado en pantalla.
  3. Elegir Dani, cambiar su tema y su avatar, y comprobar que se aplican.
  4. Salir de administración y comprobar que «+ Nuevo» vuelve a pedir el PIN.
  5. Borrar un usuario.
  6. Toma una captura de cada pantalla.
- [ ] **Step 7:** Commit con el mensaje `"Touch screens: profile picker, my profile, user admin, PIN pad; 6 themes and 20 avatars"`.

### Task 7: Diálogo de PIN en la web antigua

**Files:**
- Create: `webinterface/static/js/admin_pin.js`
- Modify: `webinterface/templates/index.html`, solo para añadir el `<script>`.
- Test: manual. No hay infraestructura de tests JS en el proyecto.

**Interfaces:**
- Consumes: el formato de error de Global Constraints y `/touch/api/admin/login` y `first_pin`.
- Comportamiento: envuelve `window.fetch` y `$.ajax` (con `ajaxError`). Ante un 403 `admin_required` o `pin_not_set`, muestra un modal con el PIN (o con la creación del primer PIN). Si se acierta, repite la petición original una vez. Si se cancela, avisa con «Requiere PIN de administrador».

- [ ] **Step 1:** Implementa `admin_pin.js` e inclúyelo en `index.html`.
- [ ] **Step 2:** Prueba manual en `http://localhost:5001/`:
  1. Sin sesión, cambiar el brillo LED muestra el modal; con el PIN correcto, el cambio se aplica.
  2. En la pestaña de canciones, cargar y practicar una canción no pide PIN.
- [ ] **Step 3:** Commit con el mensaje `"Admin PIN prompt for the classic web interface"`.

---

## Notas para quien ejecute

- Rama de trabajo: `feature/modo-tactil`, a partir de `master`.
- Olvido del PIN: por SSH, `rm data/admin.json`. La pantalla pedirá crear uno nuevo. Documéntalo en una línea en `Docs/modo_tactil.md` (Tarea 6).
- No se toca `autoinstall.sh` ni `menulcd.py`.
