# Fase 4 — Curso de piano y biblioteca local Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate the ~24-lesson beginner course as clean MIDI files, turn the local MIDI library into a deployable `Songs/` folder with a `catalog.json` in the Phase 2 format, and track per-user lesson progress (✓ passed, «siguiente» recommended) in the touch catalog.

**Architecture:** Two offline Python scripts under `scripts/` (our code, committed) that write only outside the repo's tracked tree: `scripts/course/generate_course.py` writes lesson MIDIs into `_midi_library/course/`, and `scripts/build_songs.py` assembles `_midi_library/deploy/Songs/` (MIDIs + `catalog.json`) from `_midi_library/accepted/`, `_midi_library/catalog.json` and the course. Lesson progress is a small additive table in `ProfileManager` plus one open route for the current profile and a ✓/«Siguiente» badge in the catalog's «Curso» section. MIDI files are never committed.

**Tech Stack:** Python 3.13 + mido, Flask, SQLite, Alpine.js 2.7.3, pytest, node --test.

**Spec:** `docs/superpowers/specs/2026-12-20-modo-tactil-aprendizaje-design.md` (§4b Biblioteca, Curso de piano, Repertorio).

## Global Constraints

- No `.mid` file and no generated `catalog.json` is ever committed. Outputs go to `_midi_library/…` (git-excluded) or to a path passed on the command line; tests write to `tmp_path` only.
- Course MIDIs follow the library quality rule: type 1, exactly 3 tracks (track 0 meta: tempo, time signature, key signature, track name; track 1 «Derecha»; track 2 «Izquierda», empty except end-of-track when the exercise is one-handed), so the engine maps channel 1 = right hand, channel 2 = left hand. 480 ticks per beat. No drums, no program changes other than acoustic piano (program 0).
- Course tempo 60–80 BPM, time signature 4/4 or 3/4, notes within C3–C6 (MIDI 48–84), right hand ≥ C4 (60), left hand ≤ G4 (67).
- Catalog format = Phase 2 `lib/song_catalog.py`: `{"version": 1, "songs": [{file, title, composer, genre, level, hands, duration, section, lesson, source, license}]}`; genres only from `GENRES`; sections `curso`/`repertorio`.
- Spanish titles for the course («Lección 1 · Do, Re, Mi»). Lesson numbering 1–24 in 6 blocks as in the spec.
- `lib/learnmidi.py` is not modified.
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; commit only your own paths with explicit `git add`.

## Review Focus

1. A course MIDI loaded by the real engine (`lib/learnmidi.py` channel remap) lights the right hand as channel 1 and the left as channel 2 — checked with `lib/song_notes.extract_notes` giving `h` = "R"/"L" as intended. (Task 1 test.)
2. `build_songs.py` run twice on the same output is idempotent (same files, same catalog bytes) and never deletes anything outside the output folder. (Task 2 test.)
3. A library entry whose MIDI is missing, or whose style is unknown, does not crash the build: it is skipped/mapped and reported. (Task 2 test.)
4. Lesson progress is per user: Toni passing lesson 3 does not mark it for Dani; a child cannot mark another profile's lesson. (Task 3 test.)
5. «Siguiente» is the lowest-numbered lesson not yet passed; when all are passed there is no badge. (Task 3 test.)

---

### Task 1: Course generator

**Files:**
- Create: `scripts/course/__init__.py`, `scripts/course/generate_course.py`, `scripts/course/lessons.py`
- Test: `tests/test_course.py`

**Interfaces:**
- Produces:
  - `lessons.py`: `LESSONS: list[dict]` — 24 entries `{"n": int, "block": int, "title": str, "level": 1|2|3, "hands": 1|2, "tempo": int, "meter": (4,4)|(3,4), "key": "C"|"G"|"F"|"Am", "right": list[(pitch:int, beats:float)], "left": list[(pitch:int|None, beats:float)]}` where `None` is a rest and a chord is written as a tuple of pitches. Content per the spec's 6 blocks (1–4 posición de Do, 5–8 las dos manos, 9–12 escalas, 13–16 acordes, 17–20 arpegios y agilidad, 21–24 juntándolo todo); each lesson is 8–32 bars, ending on the tonic. Block 6 may use short public-domain melodies (e.g. «Oda a la alegría», «Estrellita», «Frère Jacques» arranged simply).
  - `generate_course.py`: `write_lesson(lesson: dict, path: str) -> None` and `main(argv=None) -> int` with `--out DIR` (default `_midi_library/course`), writing `Lección NN - <title>.mid` and `course.json` = list of catalog entries (`section: "curso"`, `lesson: n`, `genre: "Tradicional e infantil"`, `composer: "Curso Piano LED"`, `source: "Generado"`, `license: "Uso doméstico"`, `level`, `hands`, `duration` seconds rounded).
- [ ] **Step 1: Write failing tests** in `tests/test_course.py`: `test_24_lessons_numbered_and_blocks`, `test_lesson_ranges_and_tempo` (every pitch within the Global Constraints ranges, tempo 60–80), `test_written_midi_structure` (write all to `tmp_path`; each file type 1, 3 tracks, 480 tpb, track names, program 0), `test_hands_map_through_song_notes` (`extract_notes` on each file: right notes `h=="R"`, left `h=="L"`, one-hand lessons have no `"L"`), `test_course_json_matches_catalog_format` (`load_catalog(tmp_path)` after copying course.json into a `catalog.json` lists all 24 with section curso and lessons 1..24).
- [ ] **Step 2: Run** `PATH=/opt/homebrew/bin:$PATH .venv/bin/pytest -q tests/test_course.py` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** full suite → PASS. Then run `python -m scripts.course.generate_course` (default out) and play 3 lessons through `extract_notes` to eyeball counts.
- [ ] **Step 5: Commit** the scripts and tests (not the generated files).

### Task 2: Deployable Songs folder builder

**Files:**
- Create: `scripts/build_songs.py`
- Test: `tests/test_build_songs.py`

**Interfaces:**
- Consumes: `_midi_library/catalog.json` (keys `filename, title, composer, style, source, license, hands, level, duration_s`), `_midi_library/accepted/*.mid`, `_midi_library/course/{*.mid,course.json}`.
- Produces: `build(library_dir: str, out_dir: str, overrides: dict | None = None) -> dict` (report `{"copied": int, "skipped": [..], "unknown_styles": [..]}`) and `main(argv=None) -> int` with `--library` (default `_midi_library`), `--out` (default `_midi_library/deploy/Songs`), `--overrides` (optional JSON `{file: {field: value}}` for manual fixes).
  - Copies (not moves) every MIDI into `out_dir`, preserving file names; writes `out_dir/catalog.json` atomically, sorted by `lib.song_catalog.sort_key`.
  - Style → genre map: Baroque, Classical, Romantic, Modern, Clásica, Technique → «Clásica»; Folk, Song, Tradicional e infantil → «Tradicional e infantil»; Jazz, Popular / Dance → «Actualidad y pop»; anything else → «Sin clasificar» and listed in `unknown_styles`.
  - Library entries: `section: "repertorio"`; `level` kept from the library (1–5); `hands` kept; `duration` = round(`duration_s`).
  - Course entries copied from `course.json` as is.
  - Removes from `out_dir` only `.mid` files it wrote on a previous run that are no longer in the sources (tracked via a `.build_manifest.json` in `out_dir`); never touches other files.
- [ ] **Step 1: Write failing tests** with a fake library in `tmp_path` (3 MIDIs, one entry whose file is missing, one unknown style, a 2-lesson course): `test_build_copies_and_catalogs`, `test_genre_mapping`, `test_missing_file_skipped_and_reported`, `test_idempotent_second_run` (catalog bytes identical), `test_stale_removed_only_from_manifest` (an unrelated file in out_dir survives), `test_overrides_applied`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** full suite → PASS; then run for real (default paths) and record the report counts in the task report. **Step 5: Commit** script + tests.

### Task 3: Lesson progress per user

**Files:**
- Modify: `lib/profile_manager.py`, `webinterface/views_touch.py`, `webinterface/static/touch/catalog.js`, `webinterface/templates/touch/catalog.html`, `webinterface/static/touch/touch.css`, `webinterface/static/touch/practice.js` (summary hook)
- Test: `tests/test_lesson_progress.py`, extend `tests/js/` if a pure helper is extracted

**Interfaces:**
- Produces:
  - Table `lesson_progress(profile_id INTEGER REFERENCES profiles(id) ON DELETE CASCADE, song_name TEXT NOT NULL, stars INTEGER NOT NULL, passed_at TEXT NOT NULL, UNIQUE(profile_id, song_name))`; `ProfileManager.mark_lesson(profile_id, song_name, stars) -> None` (keeps the max stars), `get_lessons(profile_id) -> dict[str, int]` (song → stars); `forget_song` also deletes from it.
  - `POST /touch/api/me/lesson` body `{"song": str, "stars": 1|2|3}` → `{"success": true}`; only for the current profile (`no_profile` 409 otherwise); `invalid_song` 400 when the song is not a catalog entry with `section == "curso"`; stars must be int 1–3 (`bad_request`). Open route (child use), add to the guard's open list only as a `/touch/api/me/*` route consistent with how favorites are handled.
  - `GET /touch/api/songs` gains per-song `lesson_stars` (int or null) for the current profile and a top-level `next_lesson` (file name of the lowest-numbered curso lesson without progress, or null).
  - A lesson counts as passed with ≥ 2 stars in mode 0 («Esperar mis notas»); the practice summary posts it when the song is a curso lesson and the run reached the summary in mode 0 with ≥ 2 stars.
  - Catalog «Curso» cards: ✓ and the star count when passed; a «Siguiente» badge on `next_lesson`; no lesson is locked.
- [ ] **Step 1: Write failing tests**: `test_mark_and_get_per_profile`, `test_keeps_max_stars`, `test_route_requires_current_profile`, `test_route_rejects_non_course_song`, `test_songs_lists_lesson_stars_and_next`, `test_next_none_when_all_passed`, `test_forget_song_clears_progress`, a page test that the catalog template renders the badge bindings, and a practice test that the summary posts `/touch/api/me/lesson` only for curso + mode 0 + ≥2 stars (string/JS-unit level).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** full suite → PASS; manual check on a scratch copy whose Songs/ is a copy of `_midi_library/deploy/Songs` (from Task 2): the «Curso» section shows 24 lessons in order with «Siguiente» on lesson 1; insert a progress row for lesson 1 via the route (stub a profile) and see ✓ and «Siguiente» move to 2. Stop the server.
- [ ] **Step 5: Commit.**

### Task 4: Documentation

**Files:**
- Modify: `Docs/modo_tactil.md`

- [ ] **Step 1:** Add «Curso y biblioteca»: what the course is (blocks, how a lesson is passed: ≥ 2 estrellas en «Esperar mis notas», nothing is locked), how to regenerate the course and rebuild the songs folder on the Mac (`python -m scripts.course.generate_course`, `python scripts/build_songs.py`), where the output lands, and that MIDIs never go to GitHub; how to fix a wrong level (edit on the touch admin «Canciones» page, or an overrides file for rebuilds).
- [ ] **Step 2:** Full suite → PASS. Commit.
