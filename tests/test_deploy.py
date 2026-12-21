"""Phase 5 deploy: scripts/deploy/deploy.sh and rsync-exclude.txt.

Nothing here runs ssh or rsync for real: the script runs with --dry-run, or
with stub ssh/rsync/curl first on PATH that only log their argv (and stdin)."""
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
DEPLOY = REPO / "scripts" / "deploy" / "deploy.sh"
EXCLUDE = REPO / "scripts" / "deploy" / "rsync-exclude.txt"
HOST = "plv@pianoledvisualizer.local"
DIR = "/home/Piano-LED-Visualizer"


def _stub(bindir, name, body):
    path = bindir / name
    path.write_text("#!/usr/bin/env bash\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


@pytest.fixture
def bindir(tmp_path):
    """ssh/rsync stubs that log one line per call: name and NUL-free argv."""
    b = tmp_path / "bin"
    b.mkdir()
    log = tmp_path / "calls.log"
    for name in ("ssh", "rsync"):
        _stub(b, name, f'printf "{name}" >> "{log}"; printf " [%s]" "$@" >> "{log}"; '
                       f'echo >> "{log}"\n'
                       f'if [ "{name}" = rsync ] && [ "${{RSYNC_STDIN_LOG:-}}" ]; then '
                       f'cat > "$RSYNC_STDIN_LOG"; fi\n'
                       f'if [ "${{{name.upper()}_FAIL_MATCH:-}}" ]; then case "$*" in '
                       f'*"${{{name.upper()}_FAIL_MATCH}}"*) exit 1 ;; esac; fi\n'
                       f'exit "${{{name.upper()}_EXIT:-0}}"\n')
    return b


def _calls(tmp_path):
    log = tmp_path / "calls.log"
    return log.read_text().splitlines() if log.exists() else []


def _songs(tmp_path):
    songs = tmp_path / "Songs"
    songs.mkdir()
    (songs / "catalog.json").write_text("{}")
    (songs / "Bach - Air.mid").write_bytes(b"MThd")
    return songs


def _run(args, bindir, cwd=None, **extra):
    env = dict(os.environ)
    env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '/usr/bin:/bin')}"
    env.update({k: str(v) for k, v in extra.items()})
    return subprocess.run(["bash", str(DEPLOY), *[str(a) for a in args]], env=env,
                          cwd=cwd or REPO, capture_output=True, text=True, timeout=60,
                          stdin=subprocess.DEVNULL)


def _plus(out):
    return [line[2:] for line in out.splitlines() if line.startswith("+ ")]


def test_dry_run_prints_all_steps_in_order(bindir, tmp_path):
    songs = _songs(tmp_path)
    r = _run(["--dry-run", "--install-deps", "--songs", songs], bindir, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert _calls(tmp_path) == []  # nothing ran
    cmds = _plus(r.stdout)
    assert cmds[0] == f"ssh -o ConnectTimeout=8 {HOST} true"
    assert cmds[1].startswith("git ls-files -z | rsync -az --from0 --files-from=- "
                              "--exclude-from=scripts/deploy/rsync-exclude.txt --exclude=")
    assert cmds[1].endswith(f" ./ {HOST}:{DIR}/")
    for rule in _exclude_rules():
        assert f"--exclude={rule}" in cmds[1]
    assert cmds[2] == f'ssh {HOST} "cd {DIR} && .venv/bin/pip install -r requirements.txt"'
    assert re.fullmatch(
        rf'ssh {HOST} "cp -p {DIR}/Songs/catalog.json {DIR}/Songs/catalog.json.bak-\d{{14}} '
        r'2>/dev/null \|\| true"', cmds[3]), cmds[3]
    assert cmds[4] == ("rsync -az --checksum --exclude=.build_manifest.json "
                       f"--exclude=.DS_Store {songs}/ {HOST}:{DIR}/Songs/")
    assert cmds[5] == f'ssh -t {HOST} "sudo systemctl restart visualizer"'
    assert cmds[6] == f"ssh -o ConnectTimeout=5 {HOST} curl -fsS -o /dev/null http://localhost/touch"
    assert len(cmds) == 7
    assert "catalog.json" in r.stdout and "se reemplaza" in r.stdout


def test_dry_run_overrides(bindir, tmp_path):
    songs = _songs(tmp_path)
    r = _run(["--dry-run", "--host", "pi@otra.local", "--dir", "/srv/plv/",
              "--songs", songs], bindir)
    assert r.returncode == 0, r.stderr
    cmds = _plus(r.stdout)
    assert cmds[0] == "ssh -o ConnectTimeout=8 pi@otra.local true"
    assert cmds[1].endswith(" ./ pi@otra.local:/srv/plv/")
    assert f"{songs}/ pi@otra.local:/srv/plv/Songs/" in cmds[3]


def test_default_songs_dir_is_relative_to_repo(bindir):
    r = _run(["--dry-run", "--no-code", "--no-restart"], bindir)
    assert r.returncode == 0, r.stderr
    if (REPO / "_midi_library" / "deploy" / "Songs").is_dir():
        assert any(c.startswith("rsync -az --checksum --exclude=") and
                   c.endswith(f"_midi_library/deploy/Songs/ {HOST}:{DIR}/Songs/")
                   for c in _plus(r.stdout))
    else:
        assert "scripts.build_songs" in r.stdout


def test_missing_songs_dir_is_a_hint_not_a_failure(bindir, tmp_path):
    r = _run(["--dry-run", "--songs", tmp_path / "no-existe"], bindir)
    assert r.returncode == 0, r.stderr
    assert ".venv/bin/python -m scripts.build_songs" in r.stdout
    assert not any(f"{DIR}/Songs/" in c for c in _plus(r.stdout))
    assert not any("catalog.json" in c for c in _plus(r.stdout))


def test_no_delete_anywhere(bindir, tmp_path):
    text = DEPLOY.read_text()
    assert "--delete" not in text
    assert "rm -rf" not in text and "rm -r" not in text
    songs = _songs(tmp_path)
    r = _run(["--install-deps", "--songs", songs], bindir,
             RSYNC_STDIN_LOG=tmp_path / "stdin.bin")
    assert r.returncode == 0, r.stdout + r.stderr
    calls = _calls(tmp_path)
    assert calls and not any("[--delete" in c or "[--del]" in c for c in calls)
    assert not any(re.search(r"\brm\b", c) for c in calls)


def _exclude_rules():
    return [line.strip() for line in EXCLUDE.read_text().splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def test_excludes_user_state():
    rules = _exclude_rules()
    for required in ("data/", "Songs/", "_midi_library/", ".venv/", ".git/",
                     "config/settings.xml", "*.log", "config/sequences.xml",
                     "config/presets/"):
        assert required in rules
    assert "config/default_settings.xml" not in rules
    # every rule is justified by a comment just above it (or above its group)
    lines = EXCLUDE.read_text().splitlines()
    for i, line in enumerate(lines):
        if line.strip() and not line.startswith("#"):
            j = i - 1
            while j >= 0 and lines[j].strip() and not lines[j].startswith("#"):
                j -= 1
            assert j >= 0 and lines[j].startswith("#"), line


def test_code_sync_sends_filtered_tracked_files(bindir, tmp_path):
    stdin_log = tmp_path / "stdin.bin"
    r = _run(["--no-songs", "--no-restart"], bindir, RSYNC_STDIN_LOG=stdin_log)
    assert r.returncode == 0, r.stdout + r.stderr
    sent = [p for p in stdin_log.read_bytes().decode().split("\0") if p]
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True,
                             check=True).stdout.decode().split("\0")
    assert sent and set(sent) <= set(tracked)
    assert "visualizer.py" in sent
    assert "config/default_settings.xml" in sent
    assert "requirements.txt" in sent
    for p in sent:
        assert not p.startswith(("Songs/", "data/", "_midi_library/", ".venv/", ".git/",
                                 ".claude/", ".superpowers/", "config/presets/"))
        assert p not in ("config/settings.xml", "config/sequences.xml")
        assert not p.endswith(".log")
    rsync_calls = [c for c in _calls(tmp_path) if c.startswith("rsync")]
    assert len(rsync_calls) == 1
    assert rsync_calls[0].startswith(
        "rsync [-az] [--from0] [--files-from=-] "
        "[--exclude-from=scripts/deploy/rsync-exclude.txt] [--exclude=")
    assert rsync_calls[0].endswith(f"[./] [{HOST}:{DIR}/]")


@pytest.mark.skipif(not Path("/usr/bin/rsync").exists(), reason="sin rsync local")
def test_rsync_excludes_are_a_real_second_barrier(bindir, tmp_path):
    """The --exclude args deploy.sh passes stop user state even if the
    script's own filter missed it (real local rsync, no ssh, tmp to tmp)."""
    r = _run(["--no-songs", "--no-restart"], bindir)
    assert r.returncode == 0, r.stdout + r.stderr
    call = next(c for c in _calls(tmp_path) if c.startswith("rsync"))
    excludes = [a for a in re.findall(r"\[([^\]]*)\]", call) if a.startswith("--exclude=")]
    src, dst = tmp_path / "src", tmp_path / "dst"
    dst.mkdir()
    blocked = ["data/profiles.db", "data/secret_key", "Songs/mine.mid", "Songs/cache/x.p",
               "_midi_library/a.mid", ".venv/bin/pip", ".git/HEAD", "config/settings.xml",
               "config/sequences.xml", "config/presets/p.json", "visualizer.log",
               ".claude/launch.json", "lib/data/z"]
    allowed = ["visualizer.py", "config/default_settings.xml", "lib/ok.py"]
    for rel in blocked + allowed:
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text("x")
    subprocess.run(["/usr/bin/rsync", "-a", "--from0", "--files-from=-", *excludes,
                    "./", f"{dst}/"], cwd=src, input="\0".join(blocked + allowed).encode(),
                   capture_output=True, check=True)
    copied = sorted(str(p.relative_to(dst)) for p in dst.rglob("*") if p.is_file())
    assert copied == sorted(allowed)


def test_unreachable_host_stops(bindir, tmp_path):
    songs = _songs(tmp_path)
    r = _run(["--songs", songs], bindir, SSH_EXIT=255)
    assert r.returncode == 2
    assert f"No encuentro la Pi en {HOST}. ¿Está encendida y en la misma Wi-Fi?" in (
        r.stdout + r.stderr)
    calls = _calls(tmp_path)
    assert "Si te pidió la contraseña, revisa que sea la correcta." in r.stderr
    assert len(calls) == 1 and calls[0].startswith("ssh")
    assert not any(c.startswith("rsync") for c in calls)


def test_rsync_failure_stops_before_restart(bindir, tmp_path):
    songs = _songs(tmp_path)
    r = _run(["--songs", songs], bindir, RSYNC_EXIT=23)
    assert r.returncode != 0
    out = r.stdout + r.stderr
    assert "sudo chown -R plv" in out
    calls = _calls(tmp_path)
    assert not any("systemctl" in c for c in calls)
    assert sum(c.startswith("rsync") for c in calls) == 1


def test_install_deps_failure_stops(bindir, tmp_path):
    songs = _songs(tmp_path)
    r = _run(["--install-deps", "--songs", songs], bindir, SSH_FAIL_MATCH="pip install")
    assert r.returncode == 4
    calls = _calls(tmp_path)
    assert "pip install" in calls[-1]
    assert not any("catalog.json" in c or f"{DIR}/Songs/" in c for c in calls)
    assert not any("systemctl" in c or "curl" in c for c in calls)


def test_flags_skip_steps(bindir, tmp_path):
    songs = _songs(tmp_path)
    r = _run(["--dry-run", "--no-code", "--no-songs", "--no-restart", "--songs", songs],
             bindir)
    assert r.returncode == 0, r.stderr
    assert _plus(r.stdout) == [f"ssh -o ConnectTimeout=8 {HOST} true"]
    r = _run(["--dry-run", "--no-code", "--no-restart", "--songs", songs], bindir)
    cmds = _plus(r.stdout)
    assert not any("git ls-files" in c or "systemctl" in c or "curl" in c for c in cmds)
    assert any(c.startswith("rsync -az --checksum") for c in cmds)
    r = _run(["--dry-run", "--no-songs", "--songs", songs], bindir)
    cmds = _plus(r.stdout)
    assert not any(f"{DIR}/Songs/" in c for c in cmds)
    assert any("systemctl restart visualizer" in c for c in cmds)


def test_catalog_backup_before_songs(bindir, tmp_path):
    songs = _songs(tmp_path)
    r = _run(["--no-code", "--no-restart", "--songs", songs], bindir)
    assert r.returncode == 0, r.stdout + r.stderr
    calls = _calls(tmp_path)
    backup = next(i for i, c in enumerate(calls) if "catalog.json.bak-" in c)
    songs_sync = next(i for i, c in enumerate(calls) if c.startswith("rsync"))
    assert backup < songs_sync
    assert "[--checksum]" in calls[songs_sync]
    assert f"[{songs}/]" in calls[songs_sync]


def test_restart_polls_until_ready(bindir, tmp_path):
    r = _run(["--no-code", "--no-songs"], bindir)
    assert r.returncode == 0, r.stdout + r.stderr
    calls = _calls(tmp_path)
    assert any("[-t]" in c and "[sudo systemctl restart visualizer]" in c for c in calls)
    assert "curl" in calls[-1]
    assert "Listo" in r.stdout


def test_bad_option_and_help(bindir):
    r = _run(["--nope"], bindir)
    assert r.returncode != 0
    r = _run(["--help"], bindir)
    assert r.returncode == 0
    for word in ("--dry-run", "--no-code", "--no-songs", "--no-restart", "--install-deps",
                 "git status", "catalog.json"):
        assert word in r.stdout


def test_rejects_unsafe_host_or_dir(bindir):
    assert _run(["--dry-run", "--host", "pi@x; rm"], bindir).returncode != 0
    assert _run(["--dry-run", "--dir", "/home/con espacio"], bindir).returncode != 0
    assert _run(["--dry-run", "--dir", "relativa"], bindir).returncode != 0


def test_bash_syntax():
    subprocess.run(["bash", "-n", str(DEPLOY)], check=True)


@pytest.mark.skipif(not shutil.which("shellcheck"), reason="shellcheck no instalado")
def test_shellcheck():
    subprocess.run(["shellcheck", str(DEPLOY)], check=True)
