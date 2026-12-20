# Fase 3 — Administración táctil (adulto) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the adult, after entering the PIN on the 7" screen, everything §7.1 [4] of the spec lists: an admin hub, hand colours per user, free lighting, songs (upload/delete/edit catalog data), and reboot/shut down.

**Architecture:** New touch admin pages under `/touch/admin/*` that reuse the Phase 1 shell (`touch/base.html`, `adminUsers()` patterns, `adminCall`, `ensureAdmin`, overlays). New guarded JSON routes live under `/touch/api/admin/*`, so `admin_guard` protects them with no extra code. LED and system actions reuse the original `/api/change_setting` and `/api/start_animation` routes, which are already admin-only and work with the admin session cookie. Song files and catalog edits go through a new `lib/song_admin.py` with path containment and atomic writes.

**Tech Stack:** Python 3.13, Flask 3.1, SQLite (`ProfileManager`), Jinja2, Alpine.js 2.7.3, pytest, node --test.

**Spec:** `docs/superpowers/specs/2026-12-20-modo-tactil-aprendizaje-design.md` (§7.1 [4], §7.3, §9 "Colores de manos").

## Global Constraints

- All UI text in Spanish. Buttons ≥ 64 px. Screen 800×480. Admin pages use theme `PICKER_THEME` ("noche"), like `admin_users.html`.
- Every new state-changing JSON route lives under `/touch/api/admin/` (guarded). No new route may be added to `OPEN_SETTINGS`, `_OPEN_GET` or `_OPEN_POST`.
- `lib/learnmidi.py` is not modified.
- Changes to original files are minimal and additive (`ProfileManager`, `views_api.py` hardening only).
- Tests never touch the repo's `data/` or `Songs/`: use `tests/touch_harness.py` `make_client(tmp_path)` and `PLV_SONGS_DIR` pointing at a tmp dir.
- Hand colours are indexes into `hand_colorList` (0 green, 1 blue, 2 orange, 3 yellow, 4 cyan, 5 magenta, 6 red, 7 white; 8 black is never offered). Defaults: left 5, right 0.
- Song names accepted from clients: a bare file name, no `/`, `\`, NUL, no leading `.`, extension `.mid` (case-insensitive) for upload, and `realpath` contained in the songs root.
- Upload size limit stays Flask's `MAX_CONTENT_LENGTH` (32 MB); the touch upload rejects files over 5 MB with `too_large`.
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Commit only your own paths with explicit `git add`.

## Review Focus

1. A song name with `../`, an absolute path, or a symlink pointing out of `Songs/` sent to delete/edit/upload/old `remove_song`/`change_song_name`/`download_sheet_music` → 400 `invalid_song`, nothing touched outside `Songs/`. (Task 2 tests.)
2. An upload whose name already exists → 409 `exists`, existing file untouched; an upload that is not a MIDI (bad header `MThd`) → 400 `not_midi`, nothing saved. (Task 2 tests.)
3. Changing a user's hand colours while that user's song is loaded → the next load uses the new colours (`is_loaded_midi` cleared). (Task 1 test.)
4. Deleting a song that is currently loaded in the engine → refused with 409 `song_in_use` while the engine is busy. (Task 2 test.)
5. Admin session expires while an admin page is open → the next action shows the PIN pad (existing `adminCall` behaviour), never a silent failure. (Task 3 manual check.)

---

### Task 1: Hand colours per user (backend)

**Files:**
- Modify: `lib/profile_manager.py`
- Modify: `webinterface/views_touch.py`
- Test: `tests/test_hand_colors.py`

**Interfaces:**
- Produces:
  - Table `profile_defaults(profile_id INTEGER PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE, lh_color INTEGER NOT NULL DEFAULT 5, rh_color INTEGER NOT NULL DEFAULT 0)` created in `_init_db`.
  - `ProfileManager.get_hand_colors(profile_id: int) -> dict` → `{"lh": int, "rh": int}` (defaults 5/0 when no row).
  - `ProfileManager.set_hand_colors(profile_id: int, lh: int, rh: int) -> None`: upsert `profile_defaults`, then `UPDATE learning_settings SET lh_color=?, rh_color=? WHERE profile_id=?`. Raises `ValueError` for values outside 0–7.
  - `ensure_song_entries` and `update_learning_setting` insert new rows with the profile's default colours instead of the constants.
  - `GET /touch/api/admin/hand_colors` → `{"success": true, "palette": [[r,g,b] × 8], "profiles": [{"id", "name", "avatar", "lh", "rh"}]}`. Palette = first 8 entries of `hand_colorList` from `app_state.usersettings` (fallback: the list in the Global Constraints order).
  - `POST /touch/api/admin/hand_colors` body `{"profile_id": int, "lh": int, "rh": int}` → `{"success": true}`; 400 `invalid_color`, 404 `not_found`. Also clears `app_state.learning.is_loaded_midi` (guarded with getattr) when `profile_id == app_state.current_profile_id`.

- [ ] **Step 1: Write the failing tests** in `tests/test_hand_colors.py`: `test_defaults_are_5_and_0`, `test_set_updates_all_rows_and_future_songs` (create profile, ensure entries for 2 songs, set 2/6, add a 3rd song file, ensure again → all 3 rows lh 2 / rh 6), `test_invalid_color_rejected` (8, -1, "x" → 400 `invalid_color`), `test_route_requires_admin` (403 without login), `test_route_lists_profiles_with_colors`, `test_current_profile_change_clears_loaded_midi` (stub with `is_loaded_midi` Event set → cleared).
- [ ] **Step 2: Run** `PATH=/opt/homebrew/bin:$PATH .venv/bin/pytest -q tests/test_hand_colors.py` → FAIL.
- [ ] **Step 3: Implement** the table, methods and routes above.
- [ ] **Step 4: Run** the full suite → PASS.
- [ ] **Step 5: Commit** `lib/profile_manager.py webinterface/views_touch.py tests/test_hand_colors.py`.

### Task 2: Songs admin (backend) and path hardening

**Files:**
- Create: `lib/song_admin.py`
- Modify: `lib/song_catalog.py` (only to add `write_entry` / `remove_entry` helpers if cleaner there; otherwise keep them in `song_admin.py`)
- Modify: `webinterface/views_touch.py`
- Modify: `webinterface/views_api.py` (`remove_song`, `change_song_name`, `download_sheet_music` branches only)
- Test: `tests/test_song_admin.py`

**Interfaces:**
- Produces (`lib/song_admin.py`):
  - `class SongAdminError(Exception)` with attribute `code` (`invalid_song`, `exists`, `not_midi`, `too_large`, `not_found`, `invalid_field`).
  - `safe_song_path(songs_dir: str, name: str) -> str`: validates per Global Constraints, returns the real path; raises `SongAdminError("invalid_song")`.
  - `save_upload(songs_dir: str, name: str, data: bytes) -> str`: checks `.mid`, size ≤ 5 MB, `data[:4] == b"MThd"`, not existing; writes via temp file + `os.replace`; returns the final name.
  - `delete_song(songs_dir: str, name: str) -> None`: removes the `.mid`, sibling `.musicxml/.xml/.mxl/.abc`, `cache/<name>.p`, and its catalog entry.
  - `update_entry(songs_dir: str, name: str, fields: dict) -> dict`: allowed fields `title` (1–200 chars), `composer` (≤200 or null), `genre` (in `GENRES`), `level` (1–5 or null), `hands` (1, 2 or null), `section` (in `SECTIONS`), `lesson` (1–9999 or null); writes `catalog.json` atomically (temp + `os.replace`), creating `{"version": 1, "songs": []}` when absent; returns the merged song as `load_catalog` would build it. Unknown field → `invalid_field`.
- Produces (routes, all guarded):
  - `POST /touch/api/admin/songs/upload` multipart field `file` → `{"success": true, "song": name}`; errors as codes above (400/409/413-style `too_large` as 400).
  - `POST /touch/api/admin/songs/delete` body `{"song": name}` → `{"success": true}`; 409 `song_in_use` when `name == app_state.learning.current_song_name` and the engine is busy (reuse `_engine_threads`). Also deletes the song's rows from `highscores`, `learning_settings`, `favorites` via a new `ProfileManager.forget_song(song_name: str) -> None`.
  - `POST /touch/api/admin/songs/update` body `{"song": name, "fields": {...}}` → `{"success": true, "song": {...}}`.
- Hardening in `views_api.py`: `remove_song` and `change_song_name` resolve every name with `safe_song_path(songs_root, ...)` and return `{"success": false, "error": "invalid_song"}` with 400 when it raises; `download_sheet_music` builds paths from `safe_song_path` and serves with `send_file(realpath)`.

- [ ] **Step 1: Write the failing tests** in `tests/test_song_admin.py`: `test_safe_path_rejects` (parametrize `"../x.mid"`, `"/etc/passwd"`, `"a/b.mid"`, `".hidden.mid"`, `"x\x00.mid"`, a symlink `out.mid` → outside dir), `test_upload_ok_and_exists`, `test_upload_not_midi`, `test_upload_too_large`, `test_delete_removes_siblings_cache_entry_and_db_rows`, `test_delete_in_use_refused`, `test_update_entry_validates_and_writes_atomically` (bad genre → `invalid_field`; good fields → `load_catalog` returns them), `test_routes_require_admin`, `test_old_remove_song_rejects_traversal`, `test_old_change_song_name_rejects_traversal`.
- [ ] **Step 2: Run** them → FAIL.
- [ ] **Step 3: Implement** `lib/song_admin.py`, `ProfileManager.forget_song`, the routes and the hardening.
- [ ] **Step 4: Run** the full suite → PASS.
- [ ] **Step 5: Commit** the listed paths.

### Task 3: Admin hub, hand-colour page and system page

**Files:**
- Create: `webinterface/templates/touch/admin_hub.html`, `webinterface/templates/touch/admin_colors.html`, `webinterface/templates/touch/admin_system.html`
- Modify: `webinterface/views_touch.py` (page routes), `webinterface/static/touch/touch.js` (`adminHub()`, `adminColors()`, `adminSystem()`), `webinterface/static/touch/touch.css`, `webinterface/templates/touch/picker.html` and `webinterface/templates/touch/admin_users.html` (the ⚙ and back targets)
- Test: `tests/test_admin_pages.py`

**Interfaces:**
- Consumes: Task 1 routes; `/api/change_setting?setting_name=restart_rpi|turnoff_rpi|restart_visualizer&value=0`; Phase 1 helpers `adminCall`, `ensureAdmin`, `confirmAsk`, `toast`.
- Produces: pages `/touch/admin` (hub), `/touch/admin/colores`, `/touch/admin/sistema`; the picker's ⚙ now opens `/touch/admin` (after PIN), and the users page's back button returns to the hub instead of logging out.
- Hub tiles (2×3 grid, ≥ 120 px tall, icon + label): «Usuarios», «Colores de manos», «Luces», «Canciones», «Sistema», «Web completa» (opens `/` in the same tab). Header: back button = «Salir de administración» (logout → `/touch`), title «Administración», lock badge «Modo adulto». Footer: «Cambiar PIN» (reuse the existing flow).
- Colours page: one row per user (avatar, name, a left-hand swatch and a right-hand swatch). Tapping a swatch opens an 8-colour palette sheet (swatches ≥ 64 px, current marked ✓); choosing saves immediately with a toast «Colores guardados». Same colour for both hands is allowed but shows a hint «Las dos manos tendrán el mismo color».
- System page: «Reiniciar el programa» (restart_visualizer), «Reiniciar la Pi» (restart_rpi), «Apagar la Pi» (turnoff_rpi), each behind `confirmAsk` with `danger: true`; after confirming, show a full-screen message «Reiniciando… espera un minuto» / «Apagando… cuando se apague la luz verde de la Pi, ya puedes desenchufarla» and poll `/touch/api/admin/status` every 3 s to return to `/touch` when the server is back (restart cases only).

- [ ] **Step 1: Write the failing tests** in `tests/test_admin_pages.py`: each page returns 200 and contains its title; picker contains a link/handler to `/touch/admin`; hub contains the six tile labels; system page buttons reference the three setting names; no page includes `innerHTML`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** pages, JS and CSS.
- [ ] **Step 4: Run** the full suite → PASS. Manual check at 800×480 on a scratch copy (dev server with a scratch data dir, never the repo's `data/`): PIN → hub → colours change persists after reload; system buttons show the confirm (do not confirm reboot/shutdown on the Mac; confirm «Reiniciar el programa» only if the command is harmless on macOS — it runs `sudo systemctl`, so expect a failure toast and verify it is shown). Stop the server.
- [ ] **Step 5: Commit** the listed paths.

### Task 4: Free lighting page

**Files:**
- Create: `webinterface/templates/touch/admin_lights.html`
- Modify: `webinterface/views_touch.py` (page route `/touch/admin/luces`), `webinterface/static/touch/touch.js` (`adminLights()`), `webinterface/static/touch/touch.css`
- Test: `tests/test_admin_pages.py` (extend)

**Interfaces:**
- Consumes (all existing, admin-only, GET): `/api/change_setting?setting_name=brightness&value=0..100`, `…=led_color&value=RRGGBB`, `…=color_mode&value=Rainbow`, `…=light_mode&value=Normal|Fading`, `…=clean_ledstrip&value=0`, `/api/start_animation?name=<id>` and `name=stop`; current values from `/api/get_settings` if it exists (else start with brightness 50 and no selection).
- Page layout: «Brillo» − / value % / + (steps of 10, 0–100); «Color» 8 swatches (the hand palette plus a rainbow swatch that sets `color_mode=Rainbow`); «Al pulsar teclas» toggle Normal / Se desvanece (`light_mode`); «Animaciones» tiles: Arcoíris (`rainbow`), Respirar (`breathing`), Fuegos artificiales (`fireworks`), Aurora (`aurora`), Chimenea (`fireplace`), and «Parar animación» (`stop`); «Apagar luces» (`clean_ledstrip`). Every action shows a short toast on failure; on success, the chosen tile is marked.

- [ ] **Step 1: Write the failing test** `test_lights_page` (200, contains «Brillo», «Animaciones», each animation id, `clean_ledstrip`).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the full suite → PASS; manual check at 800×480 on a scratch copy that each tap issues the expected request (Network) with 200. Stop the server.
- [ ] **Step 5: Commit.**

### Task 5: Songs admin page

**Files:**
- Create: `webinterface/templates/touch/admin_songs.html`
- Modify: `webinterface/views_touch.py` (page route `/touch/admin/canciones`), `webinterface/static/touch/touch.js` (`adminSongs()`), `webinterface/static/touch/touch.css`
- Test: `tests/test_admin_pages.py` (extend)

**Interfaces:**
- Consumes: `GET /touch/api/songs` (Phase 2), Task 2 routes.
- Layout: a search box + genre filter row; a scrolling list (one row per song: title, genre, level stars, hands 1/2, buttons «Editar» and «Borrar»); footer «Subir canción» (file input, `accept=".mid,audio/midi"`, works from a phone browser too).
- «Editar» opens a sheet: Título (text, uses the existing on-screen text input `requestText`), Género (5 buttons), Nivel (1–5 buttons + «sin nivel»), Manos (Una / Dos / ?), Sección (Curso / Repertorio) and Lección (− / + when Curso). «Guardar» posts `update`.
- «Borrar» uses `confirmAsk` danger text «Se borrará “<título>” y las puntuaciones de todos en esa canción. No se puede deshacer.»
- Upload shows progress text «Subiendo…», then the new song appears in the list with «Sin clasificar» and opens its edit sheet.

- [ ] **Step 1: Write the failing test** `test_songs_admin_page` (200, contains «Subir canción», «Editar», «Borrar», posts to the three route paths).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the full suite → PASS; manual check at 800×480 on a scratch copy with a scratch `Songs/`: upload a small MIDI, edit its genre and level, see it in `/touch/canciones` under the new genre, delete it. Stop the server.
- [ ] **Step 5: Commit.**

### Task 6: Documentation

**Files:**
- Modify: `Docs/modo_tactil.md`

- [ ] **Step 1:** Add «Administración» (how to enter, what each tile does, colours per user and why kids can't change them, lights, songs incl. uploading from the phone at `http://pianoledvisualizer.local/touch/admin/canciones`, system buttons and when to use each). Spanish, for a non-programmer.
- [ ] **Step 2:** Run the full suite → PASS. Commit.
