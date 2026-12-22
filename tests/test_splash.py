"""install_splash.sh: Plymouth boot picture. Runs only with --root on a fake system."""
import struct
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "kiosk" / "install_splash.sh"
CMDLINE = "console=tty1 root=PARTUUID=2be4eeb4-02 rootwait quiet splash consoleblank=0\n"
CONFIG = "dtparam=spi=on\n\n[cm4]\notg_mode=1\n\n[all]\n"
PLYMOUTH = "#[Daemon]\n[Daemon]\nTheme=pix\n"


@pytest.fixture
def pi(tmp_path):
    for rel, text in {"boot/firmware/cmdline.txt": CMDLINE, "boot/firmware/config.txt": CONFIG,
                      "etc/plymouth/plymouthd.conf": PLYMOUTH}.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path


def _run(root, *args):
    res = subprocess.run(["bash", str(SCRIPT), "--root", str(root), *args],
                         capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    return res.stdout


def _tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_picture_matches_the_screen():
    data = (REPO / "scripts/kiosk/splash/arranque.png").read_bytes()
    assert struct.unpack(">II", data[16:24]) == (800, 480)


def test_install_is_idempotent(pi):
    _run(pi)
    words = (pi / "boot/firmware/cmdline.txt").read_text()
    assert words.startswith(CMDLINE.strip()) and words.count("\n") == 1
    for word in ("logo.nologo", "vt.global_cursor_default=0", "loglevel=3"):
        assert words.split().count(word) == 1
    assert (pi / "boot/firmware/config.txt").read_text().rstrip().endswith("disable_splash=1")
    assert "Theme=piano-led" in (pi / "etc/plymouth/plymouthd.conf").read_text()
    assert (pi / "usr/share/plymouth/themes/piano-led/arranque.png").stat().st_size > 0
    first = _tree(pi)
    _run(pi)
    assert _tree(pi) == first


def test_uninstall_restores_everything_and_keeps_later_changes(pi):
    before = _tree(pi)
    _run(pi)
    _run(pi, "--uninstall")
    assert _tree(pi) == before
    _run(pi)
    cmdline = pi / "boot/firmware/cmdline.txt"
    cmdline.write_text(cmdline.read_text().strip() + " otro=1\n")
    _run(pi, "--uninstall")
    assert cmdline.read_text() == CMDLINE.strip() + " otro=1\n"


def test_dry_run_changes_nothing(pi):
    before = _tree(pi)
    _run(pi, "--dry-run")
    assert _tree(pi) == before
