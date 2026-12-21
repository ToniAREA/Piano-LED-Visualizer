# Fase 5 — Kiosco táctil y despliegue Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the Pi boot straight into the touch UI (full-screen browser on the official 7" screen, no cursor, no screen blanking) and give the parent a one-command way to send the code and the songs from the Mac to the Pi over SSH, with a Spanish step-by-step guide.

**Architecture:** Kiosk = a second systemd unit `plv-kiosk.service` that runs `cage` (Wayland kiosk compositor) with Chromium in `--kiosk` mode pointed at `http://localhost/touch`, started only after a wait script sees the visualizer answer. Installed by an idempotent `scripts/kiosk/install_kiosk.sh` run on the Pi. Deploy = `scripts/deploy/deploy.sh` run on the Mac: rsync of the git-tracked files (no GitHub push needed), rsync of `_midi_library/deploy/Songs/` into the Pi's `Songs/` (never deleting), then `systemctl restart visualizer`. Everything has a `--dry-run` that prints the exact commands, which is what the tests check.

**Tech Stack:** bash, systemd, cage, chromium (Raspberry Pi OS Bookworm), rsync, ssh, pytest.

**Spec:** `docs/superpowers/specs/2026-12-20-modo-tactil-aprendizaje-design.md` (§ despliegue / kiosco).

## Global Constraints

- Pi defaults: host `pianoledvisualizer.local`, user `plv`, project dir `/home/Piano-LED-Visualizer`, visualizer unit `visualizer.service`, web on port 80. All overridable by flags/env.
- Nothing is ever deleted on the Pi by these scripts: no `rsync --delete`, no `rm -rf`. The Pi's `data/` (profiles.db, PIN, secret key), `config/` user files, `Songs/` user uploads and `.venv/` are never overwritten by the code sync.
- Scripts: `#!/usr/bin/env bash`, `set -euo pipefail`, `--help`, `--dry-run`; idempotent (running twice changes nothing the second time).
- Kiosk: Chromium flags include `--kiosk --noerrdialogs --disable-infobars --disable-session-crashed-bubble --disable-features=TranslateUI --overscroll-history-navigation=0 --check-for-update-interval=31536000`, a dedicated `--user-data-dir` under the kiosk user's home; touch UI URL `http://localhost/touch`; cursor hidden; screen never blanks; restarts on crash (`Restart=always`, `RestartSec=3`).
- No secrets in scripts or docs; SSH uses the user's own key/password interactively.
- Tests never execute ssh/rsync/apt/systemctl for real: they run the scripts with `--dry-run` (and a fake `PATH` where needed) and assert the printed commands.
- Docs in Spanish, for a parent who is not a developer.
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; commit only your own paths.

## Review Focus

1. The kiosk starts before the visualizer is ready (cold boot): the browser must not land on an error page forever — the wait script blocks until `/touch` answers (max 180 s, then launches anyway and Chromium's own retry page is acceptable). (Task 1 test.)
2. Running the deploy with the Pi's songs folder containing user-uploaded songs: they survive. (Task 2 test: no `--delete` anywhere, exclusions present.)
3. Code sync must not overwrite `data/`, `config/settings.xml`-style user state, `Songs/`, `_midi_library/`, `.venv/`, `.git/`. (Task 2 test.)
4. Host unreachable / ssh fails: the deploy stops at the first failure with a clear Spanish message, not a half-done restart. (Task 2 test with a fake ssh returning 255.)
5. Installing the kiosk twice does not duplicate config lines or units. (Task 1 test on a fake root.)

---

### Task 1: Kiosk on the Pi

**Files:**
- Create: `systemd/plv-kiosk.service`, `scripts/kiosk/install_kiosk.sh`, `scripts/kiosk/start_kiosk.sh`
- Test: `tests/test_kiosk.py`

**Interfaces:**
- `start_kiosk.sh`: env `PLV_URL` (default `http://localhost/touch`), `PLV_WAIT_MAX` (default 180), `PLV_BROWSER` (default first of `chromium-browser`, `chromium`); polls `curl -fsS -o /dev/null $PLV_URL` every 2 s until success or max, then `exec cage -- $BROWSER <flags> $PLV_URL`. `--dry-run` prints the final command instead of exec (and does not wait when `PLV_WAIT_MAX=0`).
- `plv-kiosk.service`: `After=visualizer.service systemd-user-sessions.service`, `Wants=visualizer.service`, `Conflicts=getty@tty1.service`, runs as user `plv` on `tty1` (`TTYPath=/dev/tty1`, `PAMName=login`, `StandardInput=tty`), `ExecStart=/home/Piano-LED-Visualizer/scripts/kiosk/start_kiosk.sh`, `Restart=always`, `RestartSec=3`, `WantedBy=graphical.target`.
- `install_kiosk.sh [--user plv] [--dir /home/Piano-LED-Visualizer] [--root /] [--dry-run]`: apt installs `cage chromium-browser curl` (prints only in dry-run), installs the unit into `$ROOT/etc/systemd/system/` with user/dir substituted, sets the default target to graphical, disables the desktop autologin session if present (`lightdm`/`wayfire` — print what it would disable; do not uninstall anything), adds `consoleblank=0` to `$ROOT/boot/firmware/cmdline.txt` only if absent, enables `plv-kiosk.service`. Hide the cursor with the method the installed cage version documents, and record the choice in the report.
- [ ] **Step 1: Failing tests:** `test_service_file_fields` (parse the unit; required keys/values), `test_start_kiosk_dry_run_flags` (env `PLV_WAIT_MAX=0`, fake PATH with a `chromium` stub; output contains every Global-Constraints flag and the URL), `test_start_kiosk_waits_until_up` (fake `curl` that fails twice then succeeds, `PLV_WAIT_MAX=10`; it reaches the launch line), `test_install_idempotent` (run `--root tmp --dry-run=false` with stub `apt-get`/`systemctl` on PATH twice; cmdline has exactly one `consoleblank=0`, one unit file), `test_bash_syntax` (`bash -n` all scripts; `shellcheck` too if installed, else skip).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** full suite → PASS. **Step 5: Commit.**

### Task 2: Deploy from the Mac

**Files:**
- Create: `scripts/deploy/deploy.sh`, `scripts/deploy/rsync-exclude.txt`
- Test: `tests/test_deploy.py`

**Interfaces:**
- `deploy.sh [--host plv@pianoledvisualizer.local] [--dir /home/Piano-LED-Visualizer] [--songs _midi_library/deploy/Songs] [--no-code] [--no-songs] [--no-restart] [--install-deps] [--dry-run]`.
  1. Checks: run from repo root; `git status --porcelain` clean or prints a warning (does not stop); `ssh -o ConnectTimeout=8 HOST true` must succeed, else Spanish error «No encuentro la Pi en HOST. ¿Está encendida y en la misma Wi-Fi?» and exit 2.
  2. Code: `git ls-files -z` → `rsync -az --from0 --files-from=- --exclude-from=scripts/deploy/rsync-exclude.txt ./ HOST:DIR/`. The exclude file lists at least `data/`, `Songs/`, `_midi_library/`, `.venv/`, `.git/`, `config/settings.xml` (and any other tracked file the implementer finds is user state on the Pi — check `lib/usersettings.py` and `config/`), `*.log`.
  3. `--install-deps`: `ssh HOST "cd DIR && .venv/bin/pip install -r requirements.txt"`.
  4. Songs: `rsync -az --checksum SONGS/ HOST:DIR/Songs/` (overwrites same-name files with the new build, never deletes others; `catalog.json` included). Warn that a Pi-side edited `catalog.json` (titles/levels changed on the touch admin) will be replaced, and keep a backup first: `ssh HOST "cp -p DIR/Songs/catalog.json DIR/Songs/catalog.json.bak-$(date +%Y%m%d%H%M%S) 2>/dev/null || true"`.
  5. Restart: `ssh -t HOST "sudo systemctl restart visualizer"`; then poll `ssh HOST curl -fsS -o /dev/null http://localhost/touch` up to 60 s and print «Listo» or a warning.
  - `--dry-run` prints every command (one per line, prefixed `+ `) and runs none, except local `git ls-files`.
- [ ] **Step 1: Failing tests** (fake `ssh`/`rsync` stubs on PATH that log their argv to a file): `test_dry_run_prints_all_steps_in_order`, `test_no_delete_anywhere` (no `--delete` in the script text or the logged argv), `test_excludes_user_state` (exclude file contains the required entries), `test_unreachable_host_stops` (ssh stub exits 255 → exit 2, Spanish message, rsync never called), `test_flags_skip_steps` (`--no-code --no-songs --no-restart`), `test_catalog_backup_before_songs`, `bash -n`/shellcheck.
- [ ] **Step 2–4:** FAIL → implement → full suite PASS. **Step 5: Commit.**

### Task 3: Guía de despliegue

**Files:**
- Create: `Docs/despliegue.md`; Modify: `Docs/modo_tactil.md` (replace the «fase siguiente» line with a link to `despliegue.md`), `README.md` (one line linking the touch-mode docs, under onlaj's existing content — keep their copyright/credits intact).

- [ ] **Step 1:** Write `Docs/despliegue.md` in Spanish: qué hace falta (Pi 4, pantalla oficial 7", tarjeta SD, piano con cable MIDI-USB); preparar la Pi (Raspberry Pi Imager → Raspberry Pi OS Bookworm con escritorio, usuario `plv`, Wi-Fi, SSH activado, nombre `pianoledvisualizer`); instalar el visualizador (the repo's `autoinstall_bookworm.sh`, pointing out that it clones onlaj's repo and the first `deploy.sh` replaces the code with ours); primer despliegue desde el Mac (`scripts/deploy/deploy.sh --install-deps`); instalar el kiosco (`ssh … sudo DIR/scripts/kiosk/install_kiosk.sh` then reboot); día a día (`deploy.sh` after changes, `deploy.sh --no-code` for songs only); prueba de fluidez (`/touch/banco`); problemas frecuentes (pantalla negra, «No encuentro la Pi», salir del kiosco por SSH: `sudo systemctl stop plv-kiosk`, volver atrás: `git checkout <commit>` + deploy); what is never touched (perfiles, PIN, canciones subidas).
- [ ] **Step 2:** Every command in the doc must match the scripts' real flags (verify by running them with `--help`). Full suite PASS. Commit.
