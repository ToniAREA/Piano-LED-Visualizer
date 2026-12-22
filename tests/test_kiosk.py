"""Phase 5 kiosk: systemd unit, start_kiosk.sh and install_kiosk.sh.

Nothing here runs cage, chromium, apt-get, systemctl or curl for real: the
scripts run with --dry-run and/or with stub commands first on PATH, and with
--root pointing at tmp_path."""
import configparser
import os
import shutil
import stat
import subprocess
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
UNIT = REPO / "systemd" / "plv-kiosk.service"
START = REPO / "scripts" / "kiosk" / "start_kiosk.sh"
INSTALL = REPO / "scripts" / "kiosk" / "install_kiosk.sh"
SCRIPTS = [START, INSTALL]

FLAGS = [
    "--kiosk",
    "--noerrdialogs",
    "--disable-infobars",
    "--disable-session-crashed-bubble",
    "--disable-features=Translate,TranslateUI",
    "--overscroll-history-navigation=0",
    "--check-for-update-interval=31536000",
    "--ozone-platform=wayland",
    "--no-first-run",
    "--no-default-browser-check",
]


def _stub(bindir, name, body):
    path = bindir / name
    path.write_text("#!/usr/bin/env bash\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _env(bindir, **extra):
    env = dict(os.environ)
    env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '/usr/bin:/bin')}"
    env.update({k: str(v) for k, v in extra.items()})
    return env


def _run(cmd, env, timeout=30):
    return subprocess.run(["bash", *[str(c) for c in cmd]], env=env, capture_output=True,
                          text=True, timeout=timeout)


# ---------------------------------------------------------------- unit file

def _unit():
    parser = configparser.ConfigParser(strict=True, interpolation=None)
    parser.optionxform = str  # systemd keys are case-sensitive
    parser.read_string(UNIT.read_text())
    return parser


def test_service_file_fields():
    unit = _unit()
    after = unit["Unit"]["After"].split()
    assert "visualizer.service" in after and "systemd-user-sessions.service" in after
    assert "visualizer.service" in unit["Unit"]["Wants"].split()
    assert "getty@tty1.service" in unit["Unit"]["Conflicts"].split()
    svc = unit["Service"]
    assert svc["User"] == "plv"
    assert svc["TTYPath"] == "/dev/tty1"
    assert svc["PAMName"] == "login"
    assert svc["StandardInput"] == "tty"
    assert svc["ExecStart"] == "/home/Piano-LED-Visualizer/scripts/kiosk/start_kiosk.sh"
    assert svc["Restart"] == "always"
    assert svc["RestartSec"] == "3"
    assert unit["Install"]["WantedBy"] == "graphical.target"


# ---------------------------------------------------------------- start_kiosk.sh

@pytest.fixture
def bindir(tmp_path):
    d = tmp_path / "bin"
    d.mkdir()
    return d


def test_start_kiosk_dry_run_flags(bindir, tmp_path):
    _stub(bindir, "chromium", "exit 0\n")
    _stub(bindir, "curl", "exit 7\n")  # must not even be needed with PLV_WAIT_MAX=0
    home = tmp_path / "home"
    home.mkdir()
    res = _run([START, "--dry-run"], _env(bindir, PLV_WAIT_MAX=0, HOME=home))
    assert res.returncode == 0, res.stderr
    launch = [line for line in res.stdout.splitlines() if "cage" in line]
    assert len(launch) == 1, res.stdout
    line = launch[0]
    assert "cage -- " in line
    # Raspberry Pi OS ships chromium-browser; this PATH only has the fallback
    assert " chromium " in line or line.split("cage -- ")[1].split()[0].endswith("chromium")
    for flag in FLAGS:
        assert flag in line.split(), flag
    assert f"--user-data-dir={home}/" in line
    assert line.rstrip().endswith("http://localhost/touch")
    assert not list(home.iterdir()), "dry-run must not write in the kiosk user's home"


def test_start_kiosk_prefers_chromium_browser(bindir, tmp_path):
    _stub(bindir, "chromium", "exit 0\n")
    _stub(bindir, "chromium-browser", "exit 0\n")
    res = _run([START, "--dry-run"], _env(bindir, PLV_WAIT_MAX=0, HOME=tmp_path))
    assert res.returncode == 0, res.stderr
    assert "cage -- chromium-browser " in res.stdout


def test_start_kiosk_env_overrides(bindir, tmp_path):
    res = _run([START, "--dry-run"],
               _env(bindir, PLV_WAIT_MAX=0, HOME=tmp_path, PLV_BROWSER="mybrowser",
                    PLV_URL="http://127.0.0.1:8080/touch"))
    assert res.returncode == 0, res.stderr
    assert "cage -- mybrowser " in res.stdout
    assert res.stdout.rstrip().endswith("http://127.0.0.1:8080/touch")


def test_start_kiosk_waits_until_up(bindir, tmp_path):
    counter = tmp_path / "curl-count"
    _stub(bindir, "chromium", "exit 0\n")
    _stub(bindir, "curl", f"""
n=$(cat "{counter}" 2>/dev/null || echo 0)
n=$((n + 1))
echo "$n" > "{counter}"
echo "$*" >> "{tmp_path}/curl-args"
[ "$n" -ge 3 ]
""")
    res = _run([START, "--dry-run"], _env(bindir, PLV_WAIT_MAX=10, HOME=tmp_path))
    assert res.returncode == 0, res.stderr
    assert counter.read_text().strip() == "3"  # failed twice, answered the third time
    args = (tmp_path / "curl-args").read_text().splitlines()[0].split()
    assert args == ["-fsS", "--max-time", "3", "-o", "/dev/null", "http://localhost/touch"]
    assert "cage -- chromium " in res.stdout


def test_start_kiosk_launches_anyway_after_max(bindir, tmp_path):
    """Cold boot with the visualizer never answering: after PLV_WAIT_MAX the
    browser starts anyway (its own retry page is acceptable)."""
    _stub(bindir, "chromium", "exit 0\n")
    _stub(bindir, "curl", "exit 7\n")
    t0 = time.monotonic()
    res = _run([START, "--dry-run"], _env(bindir, PLV_WAIT_MAX=2, HOME=tmp_path))
    elapsed = time.monotonic() - t0
    assert res.returncode == 0, res.stderr
    assert "cage -- chromium " in res.stdout
    assert elapsed < 8


def test_start_kiosk_hung_curl_cannot_extend_the_wait(bindir, tmp_path):
    """A curl that hangs (ignoring --max-time) must not stall the kiosk past PLV_WAIT_MAX."""
    _stub(bindir, "chromium", "exit 0\n")
    _stub(bindir, "curl", "exec sleep 30\n")
    t0 = time.monotonic()
    res = _run([START, "--dry-run"], _env(bindir, PLV_WAIT_MAX=2, HOME=tmp_path), timeout=20)
    elapsed = time.monotonic() - t0
    assert res.returncode == 0, res.stderr
    assert "cage -- chromium " in res.stdout
    assert elapsed < 6, elapsed


def test_start_kiosk_flags_are_safe(bindir, tmp_path):
    res = _run([START, "--dry-run"], _env(bindir, PLV_WAIT_MAX=0, HOME=tmp_path, PLV_BROWSER="chromium"))
    assert res.returncode == 0, res.stderr
    assert "--hide-crash-restore-bubble" in res.stdout.split()
    assert "--no-sandbox" not in res.stdout
    assert "--remote-debugging" not in res.stdout


@pytest.mark.parametrize("degrees,expected", [
    ("0", "cage -- chromium "),
    ("90", "cage -r -- chromium "),
    ("180", "cage -r -r -- chromium "),
    ("270", "cage -r -r -r -- chromium "),
])
def test_start_kiosk_rotation(bindir, tmp_path, degrees, expected):
    """PLV_ROTATE becomes one cage -r per 90 degrees (cage 0.1.x: up to three)."""
    res = _run([START, "--dry-run"], _env(bindir, PLV_WAIT_MAX=0, HOME=tmp_path,
                                          PLV_BROWSER="chromium", PLV_ROTATE=degrees))
    assert res.returncode == 0, res.stderr
    assert expected in res.stdout
    assert res.stderr == ""


def test_start_kiosk_bad_rotation_still_starts(bindir, tmp_path):
    res = _run([START, "--dry-run"], _env(bindir, PLV_WAIT_MAX=0, HOME=tmp_path,
                                          PLV_BROWSER="chromium", PLV_ROTATE="45"))
    assert res.returncode == 0, res.stderr
    assert "cage -- chromium " in res.stdout
    assert "-r" not in res.stdout.split()
    assert "PLV_ROTATE=45 no es válido" in res.stderr


def test_start_kiosk_help_mentions_rotation(bindir):
    res = _run([START, "--help"], _env(bindir))
    assert res.returncode == 0
    assert "PLV_ROTATE" in res.stdout and "270" in res.stdout


def test_unit_never_runs_as_root():
    svc = _unit()["Service"]
    assert svc.get("User") not in (None, "", "root", "0")
    assert "--no-sandbox" not in UNIT.read_text()


# ---------------------------------------------------------------- install_kiosk.sh

SYSTEMCTL_STUB = r"""
# Stateful fake systemctl: state lives in files under $FAKE_STATE.
echo "systemctl $*" >> "$FAKE_STATE/calls.log"
args=()
for a in "$@"; do
  case "$a" in --root=*) ;; *) args+=("$a") ;; esac
done
case "${args[0]}" in
  is-enabled)
    if [ -f "$FAKE_STATE/enabled-${args[1]}" ]; then echo enabled; exit 0; fi
    if [ -f "$FAKE_STATE/exists-${args[1]}" ]; then echo disabled; exit 1; fi
    echo "Failed to get unit file state for ${args[1]}" >&2; exit 1 ;;
  enable) touch "$FAKE_STATE/enabled-${args[1]}" "$FAKE_STATE/exists-${args[1]}" ;;
  disable) rm -f "$FAKE_STATE/enabled-${args[1]}" ;;
  get-default) cat "$FAKE_STATE/default-target" ;;
  set-default) echo "${args[1]}" > "$FAKE_STATE/default-target" ;;
esac
exit 0
"""


@pytest.fixture
def pi(tmp_path, bindir):
    """A fake Pi: root dir with a cmdline.txt, stubs for apt-get/systemctl."""
    root = tmp_path / "root"
    (root / "boot" / "firmware").mkdir(parents=True)
    (root / "boot" / "firmware" / "cmdline.txt").write_text(
        "console=serial0,115200 console=tty1 root=PARTUUID=abc-02 rootfstype=ext4 fsck.repair=yes rootwait\n")
    (root / "home" / "Piano-LED-Visualizer" / "scripts" / "kiosk").mkdir(parents=True)
    shutil.copy(START, root / "home" / "Piano-LED-Visualizer" / "scripts" / "kiosk" / "start_kiosk.sh")
    state = tmp_path / "fake-state"
    state.mkdir()
    (state / "default-target").write_text("multi-user.target\n")
    (state / "enabled-lightdm.service").touch()
    (state / "exists-lightdm.service").touch()
    _stub(bindir, "systemctl", SYSTEMCTL_STUB)
    _stub(bindir, "apt-get", 'echo "apt-get $*" >> "$FAKE_STATE/calls.log"\n')
    env = _env(bindir, FAKE_STATE=state)

    class Pi:
        pass

    p = Pi()
    p.root, p.state, p.env = root, state, env
    p.calls = lambda: (state / "calls.log").read_text().splitlines() if (state / "calls.log").exists() else []
    p.cmdline = lambda: (root / "boot" / "firmware" / "cmdline.txt").read_text()
    p.unit = root / "etc" / "systemd" / "system" / "plv-kiosk.service"
    p.statefile = root / "etc" / "plv-kiosk.state"
    return p


def _install(pi, *args):
    return _run([INSTALL, "--root", pi.root, *args], pi.env)


def test_install_idempotent(pi):
    res = _install(pi, "--dry-run=false")
    assert res.returncode == 0, res.stdout + res.stderr
    first_cmdline, first_unit = pi.cmdline(), pi.unit.read_text()
    first_state = pi.statefile.read_text()

    res = _install(pi)
    assert res.returncode == 0, res.stdout + res.stderr

    assert pi.cmdline().count("consoleblank=0") == 1
    assert pi.cmdline() == first_cmdline
    assert len(pi.cmdline().splitlines()) == 1  # cmdline.txt must stay one line
    assert sorted(p.name for p in pi.unit.parent.iterdir()) == ["plv-kiosk.service"]
    assert pi.unit.read_text() == first_unit
    # the second run must not forget that the first one disabled lightdm
    assert pi.statefile.read_text() == first_state
    assert "lightdm_disabled=1" in first_state
    assert "default_target_previous=multi-user.target" in first_state

    calls = pi.calls()
    assert "apt-get install -y cage chromium-browser curl" in calls
    assert sum("disable lightdm.service" in c for c in calls) == 1
    assert any("set-default graphical.target" in c for c in calls)
    assert any(c.endswith("enable plv-kiosk.service") for c in calls)
    assert (pi.state / "default-target").read_text().strip() == "graphical.target"
    assert not (pi.state / "enabled-lightdm.service").exists()
    assert (pi.state / "enabled-plv-kiosk.service").exists()


def test_install_unit_substitution(pi):
    res = _install(pi, "--user", "kiosko", "--dir", "/opt/plv")
    assert res.returncode == 0, res.stdout + res.stderr
    text = pi.unit.read_text()
    assert "User=kiosko" in text
    assert "ExecStart=/opt/plv/scripts/kiosk/start_kiosk.sh" in text
    assert "/home/Piano-LED-Visualizer" not in text
    assert "User=plv" not in text


def test_install_dry_run_writes_nothing(pi):
    before = sorted(str(p) for p in pi.root.rglob("*"))
    cmdline = pi.cmdline()
    res = _install(pi, "--dry-run")
    assert res.returncode == 0, res.stdout + res.stderr
    assert sorted(str(p) for p in pi.root.rglob("*")) == before
    assert pi.cmdline() == cmdline
    out = res.stdout
    assert "apt-get install -y cage chromium-browser curl" in out
    assert "disable lightdm.service" in out
    assert "set-default graphical.target" in out
    assert "enable plv-kiosk.service" in out
    assert "consoleblank=0" in out
    # nothing that changes state was executed; read-only queries are allowed
    for call in pi.calls():
        assert any(q in call for q in ("is-enabled", "get-default")), call


def test_install_prefers_boot_firmware(pi):
    legacy = pi.root / "boot" / "cmdline.txt"
    legacy.write_text("console=tty1 rootwait\n")
    res = _install(pi)
    assert res.returncode == 0, res.stdout + res.stderr
    assert "consoleblank=0" in pi.cmdline()
    assert legacy.read_text() == "console=tty1 rootwait\n"


def test_install_writes_cmdline_safely_with_backup(pi):
    original = pi.cmdline()
    assert _install(pi).returncode == 0
    fw = pi.root / "boot" / "firmware"
    assert (fw / "cmdline.txt.plv-bak").read_text() == original
    assert not list(fw.glob("*.plv-new"))
    assert not list(pi.unit.parent.glob("*.plv-new"))
    assert _install(pi).returncode == 0  # the backup is one-time: keeps the original
    assert (fw / "cmdline.txt.plv-bak").read_text() == original


def test_install_replaces_and_restores_other_consoleblank(pi):
    path = pi.root / "boot" / "firmware" / "cmdline.txt"
    path.write_text("console=tty1 consoleblank=600 rootwait\n")
    assert _install(pi).returncode == 0
    assert path.read_text() == "console=tty1 consoleblank=0 rootwait\n"
    assert "consoleblank_previous=600" in pi.statefile.read_text()
    assert _install(pi).returncode == 0
    assert path.read_text() == "console=tty1 consoleblank=0 rootwait\n"
    assert _install(pi, "--uninstall").returncode == 0
    assert path.read_text() == "console=tty1 consoleblank=600 rootwait\n"


def test_install_records_lightdm_disabled_on_later_run(pi):
    """lightdm off at first install (state 0), re-enabled by hand, then a
    second install disables it: the state must now say 1."""
    (pi.state / "enabled-lightdm.service").unlink()
    assert _install(pi).returncode == 0
    assert "lightdm_disabled=0" in pi.statefile.read_text()
    (pi.state / "enabled-lightdm.service").touch()
    assert _install(pi).returncode == 0
    text = pi.statefile.read_text()
    assert "lightdm_disabled=1" in text and "lightdm_disabled=0" not in text
    assert _install(pi, "--uninstall").returncode == 0
    assert (pi.state / "enabled-lightdm.service").exists()


def test_install_refuses_root_user(pi):
    for user in ("root",):
        res = _install(pi, "--user", user)
        assert res.returncode != 0
        assert not pi.unit.exists()


@pytest.mark.skipif(os.geteuid() == 0, reason="the check is about non-root callers")
def test_install_requires_root_on_real_system(bindir):
    res = _run([INSTALL], _env(bindir))
    assert res.returncode == 1
    assert "sudo" in res.stderr


def _getent_stub(bindir):
    # getent that knows no user at all (as if the kiosk user had been deleted)
    _stub(bindir, "getent", "exit 2\n")
    _stub(bindir, "systemctl", "exit 0\n")


def test_uninstall_skips_the_user_check(bindir):
    """--uninstall must work even when the kiosk user no longer exists."""
    _getent_stub(bindir)
    res = _run([INSTALL, "--uninstall", "--dry-run", "--user", "nadie_plv_test"], _env(bindir))
    assert res.returncode == 0, res.stdout + res.stderr
    assert "No existe el usuario" not in res.stderr
    assert "Simulación" in res.stdout


def test_install_still_checks_the_user(bindir):
    _getent_stub(bindir)
    res = _run([INSTALL, "--dry-run", "--user", "nadie_plv_test"], _env(bindir))
    assert res.returncode == 2
    assert "No existe el usuario 'nadie_plv_test'" in res.stderr


def test_install_cmdline_fallback(pi):
    (pi.root / "boot" / "firmware" / "cmdline.txt").unlink()
    (pi.root / "boot" / "firmware").rmdir()
    legacy = pi.root / "boot" / "cmdline.txt"
    legacy.write_text("console=tty1 root=PARTUUID=abc-02 rootwait\n")
    res = _install(pi)
    assert res.returncode == 0, res.stdout + res.stderr
    assert legacy.read_text() == "console=tty1 root=PARTUUID=abc-02 rootwait consoleblank=0\n"


def test_install_no_lightdm_left_alone(pi):
    (pi.state / "enabled-lightdm.service").unlink()
    (pi.state / "exists-lightdm.service").unlink()
    res = _install(pi)
    assert res.returncode == 0, res.stdout + res.stderr
    assert not any("disable lightdm" in c for c in pi.calls())
    assert "lightdm_disabled=0" in pi.statefile.read_text()


def test_uninstall_reverts_exactly(pi):
    assert _install(pi).returncode == 0
    res = _install(pi, "--uninstall")
    assert res.returncode == 0, res.stdout + res.stderr
    calls = pi.calls()
    assert any(c.endswith("disable plv-kiosk.service") for c in calls)
    assert not pi.unit.exists()
    assert (pi.state / "enabled-lightdm.service").exists()  # re-enabled
    assert (pi.state / "default-target").read_text().strip() == "multi-user.target"
    assert "consoleblank=0" not in pi.cmdline()
    assert pi.cmdline() == (
        "console=serial0,115200 console=tty1 root=PARTUUID=abc-02 rootfstype=ext4 fsck.repair=yes rootwait\n")
    assert not pi.statefile.exists()
    # the code itself is never deleted
    assert (pi.root / "home" / "Piano-LED-Visualizer" / "scripts" / "kiosk" / "start_kiosk.sh").exists()


def test_uninstall_does_not_enable_lightdm_it_did_not_disable(pi):
    (pi.state / "enabled-lightdm.service").unlink()  # installed but disabled before us
    assert _install(pi).returncode == 0
    res = _install(pi, "--uninstall")
    assert res.returncode == 0, res.stdout + res.stderr
    assert not any("enable lightdm" in c and "disable" not in c for c in pi.calls())
    assert not (pi.state / "enabled-lightdm.service").exists()


def test_uninstall_keeps_consoleblank_that_was_already_there(pi):
    path = pi.root / "boot" / "firmware" / "cmdline.txt"
    path.write_text("console=tty1 rootwait consoleblank=0\n")
    assert _install(pi).returncode == 0
    assert _install(pi, "--uninstall").returncode == 0
    assert path.read_text() == "console=tty1 rootwait consoleblank=0\n"


def test_uninstall_dry_run_writes_nothing(pi):
    assert _install(pi).returncode == 0
    before = {str(p): p.read_bytes() for p in pi.root.rglob("*") if p.is_file()}
    ncalls = len(pi.calls())
    res = _install(pi, "--uninstall", "--dry-run")
    assert res.returncode == 0, res.stdout + res.stderr
    assert {str(p): p.read_bytes() for p in pi.root.rglob("*") if p.is_file()} == before
    assert len(pi.calls()) == ncalls
    assert "disable plv-kiosk.service" in res.stdout
    assert "enable lightdm.service" in res.stdout


# ---------------------------------------------------------------- generic

@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_help(script, bindir):
    res = _run([script, "--help"], _env(bindir))
    assert res.returncode == 0
    assert "--dry-run" in res.stdout


def test_install_rejects_unknown_option(bindir):
    res = _run([INSTALL, "--nope"], _env(bindir))
    assert res.returncode != 0


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_bash_syntax(script):
    text = script.read_text()
    assert text.startswith("#!/usr/bin/env bash\n")
    assert "set -euo pipefail" in text
    assert "rm -rf" not in text
    assert os.access(script, os.X_OK), f"{script.name} must be executable"
    res = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    shellcheck = shutil.which("shellcheck")
    if shellcheck:
        res = subprocess.run([shellcheck, str(script)], capture_output=True, text=True)
        assert res.returncode == 0, res.stdout
