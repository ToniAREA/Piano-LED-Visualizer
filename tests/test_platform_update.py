"""Updates come from the ToniAREA fork, never from upstream, and never wipe the Pi's own files."""
import os
import subprocess
import sys
from unittest.mock import patch

import pytest

sys.path.append("./")
from lib import platform as plat  # noqa: E402
from lib.platform import PlatformRasp  # noqa: E402

OLD = "a" * 40
NEW = "b" * 40


class FakeGit:
    """Stand-in for subprocess.run that answers git commands and records every call."""

    def __init__(self, root, head=OLD, remote=NEW, behind="3", fetch_rc=0, reset_rc=0, pip_rc=0,
                 timeout_on=None):
        self.root, self.head, self.remote, self.behind = root, head, remote, behind
        self.fetch_rc, self.reset_rc, self.pip_rc = fetch_rc, reset_rc, pip_rc
        self.timeout_on = timeout_on
        self.calls = []

    def git_args(self, cmd):
        i = cmd.index("git")
        assert cmd[i + 1] == "-C" and cmd[i + 2] == str(self.root), cmd
        return cmd[i + 3:]

    def __call__(self, cmd, *args, **kwargs):
        self.calls.append(cmd)
        ok = lambda out="": subprocess.CompletedProcess(cmd, 0, out, "")  # noqa: E731
        if "git" not in cmd:  # pip
            return subprocess.CompletedProcess(cmd, self.pip_rc, "", "pip broke" if self.pip_rc else "")
        g = self.git_args(cmd)
        if self.timeout_on and g[0] == self.timeout_on:
            raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout", 0))
        if g[0] == "fetch":
            if self.fetch_rc:
                return subprocess.CompletedProcess(cmd, self.fetch_rc, "", "fatal: unable to access")
            return ok()
        if g[:2] == ["rev-parse", "HEAD"]:
            return ok(self.head + "\n")
        if g[:2] == ["rev-parse", "FETCH_HEAD"]:
            return ok(self.remote + "\n")
        if g[0] == "rev-list":
            return ok(self.behind + "\n")
        if g[0] == "reset":
            if self.reset_rc:
                return subprocess.CompletedProcess(cmd, 1, "", "reset failed")
            # Simulate git rewriting the tracked user-state file.
            seq = self.root / "config" / "sequences.xml"
            if seq.exists():
                seq.write_text("<from-git/>")
            self.head = self.remote
            return ok()
        raise AssertionError(f"unexpected git command: {g}")

    def git_calls(self):
        return [self.git_args(c) for c in self.calls if "git" in c]


@pytest.fixture
def repo(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "sequences.xml").write_text("<mine/>")
    (tmp_path / "requirements.txt").write_text("")
    with patch.object(PlatformRasp, "_project_root", staticmethod(lambda: str(tmp_path))), \
            patch.object(PlatformRasp, "_os_codename", staticmethod(lambda: "bookworm")):
        PlatformRasp.update_status = {"state": "idle"}
        PlatformRasp.update_check = {"state": "unknown"}
        yield tmp_path


def run_with(fake, fn, *args):
    with patch("lib.platform.subprocess.run", side_effect=fake):
        return fn(*args)


def test_check_fetches_the_fork_master_by_url(repo):
    fake = FakeGit(repo)
    result = run_with(fake, PlatformRasp.check_for_update)
    assert fake.git_calls()[0] == ["fetch", "--quiet", plat.UPDATE_REPO_URL, "master"]
    assert plat.UPDATE_REPO_URL == "https://github.com/ToniAREA/Piano-LED-Visualizer.git"
    assert result["state"] == "available"
    assert result["commits"] == 3
    assert result["version"] == OLD[:7] and result["latest"] == NEW[:7]
    assert PlatformRasp.update_check is result


def test_check_never_touches_files(repo):
    fake = FakeGit(repo)
    run_with(fake, PlatformRasp.check_for_update)
    assert not any(g[0] in ("reset", "clean", "pull", "checkout") for g in fake.git_calls())
    assert (repo / "config" / "sequences.xml").read_text() == "<mine/>"


def test_check_up_to_date(repo):
    result = run_with(FakeGit(repo, remote=OLD, behind="0"), PlatformRasp.check_for_update)
    assert result["state"] == "up_to_date"


def test_check_without_network_reports_error(repo):
    result = run_with(FakeGit(repo, fetch_rc=128), PlatformRasp.check_for_update)
    assert result["state"] == "error"
    assert "unable to access" in result["detail"]


def test_check_timeout_reports_error(repo):
    result = run_with(FakeGit(repo, timeout_on="fetch"), PlatformRasp.check_for_update)
    assert result["state"] == "error"


def test_check_without_git_clone(repo):
    os.rmdir(repo / ".git")
    fake = FakeGit(repo)
    result = run_with(fake, PlatformRasp.check_for_update)
    assert result["state"] == "no_git"
    assert fake.calls == []


def test_check_while_installing_is_busy(repo):
    assert PlatformRasp.update_lock.acquire(blocking=False)
    try:
        fake = FakeGit(repo)
        result = run_with(fake, PlatformRasp.check_for_update)
        assert result["state"] == "busy"
        assert fake.calls == []
    finally:
        PlatformRasp.update_lock.release()


def test_git_runs_as_folder_owner(repo):
    fake = FakeGit(repo)
    with patch("lib.platform.os.geteuid", return_value=0, create=True):
        run_with(fake, PlatformRasp.check_for_update)
    owner = os.stat(repo).st_uid
    assert fake.calls[0][:3] == ["sudo", "-u", f"#{owner}"]


def test_git_without_sudo_when_already_owner(repo):
    fake = FakeGit(repo)
    with patch("lib.platform.os.geteuid", return_value=os.stat(repo).st_uid, create=True):
        run_with(fake, PlatformRasp.check_for_update)
    assert fake.calls[0][0] == "git"


def install(repo, fake, restart=False):
    with patch.object(PlatformRasp, "restart_visualizer") as restart_mock, \
            patch("lib.platform.threading.Timer") as timer:
        timer.side_effect = lambda delay, fn: type("T", (), {"start": lambda self: fn(),
                                                              "daemon": True})()
        assert PlatformRasp.update_lock.acquire(blocking=False), "lock left held by an earlier test"
        try:
            state = run_with(fake, PlatformRasp._run_update, restart)
        finally:
            if PlatformRasp.update_lock.locked():
                try:
                    PlatformRasp.update_lock.release()
                except RuntimeError:
                    pass
    return state, restart_mock


def test_install_resets_to_fork_and_keeps_user_files(repo):
    (repo / "config" / "presets").mkdir()
    (repo / "config" / "presets" / "mine.json").write_text("{}")
    fake = FakeGit(repo)
    state, restart = install(repo, fake)
    gits = fake.git_calls()
    assert ["fetch", "--quiet", plat.UPDATE_REPO_URL, "master"] in gits
    assert ["reset", "--hard", "FETCH_HEAD"] in gits
    assert not any(g[0] in ("clean", "pull", "checkout") for g in gits)
    assert state == "finished"
    assert PlatformRasp.update_status["version"] == NEW[:7]
    assert (repo / "config" / "sequences.xml").read_text() == "<mine/>"
    assert (repo / "config" / "presets" / "mine.json").exists()
    assert PlatformRasp.update_check["state"] == "up_to_date"
    restart.assert_not_called()


def test_install_with_restart_restarts_service(repo):
    state, restart = install(repo, FakeGit(repo), restart=True)
    assert state == "finished"
    restart.assert_called_once()


def test_install_when_up_to_date_does_nothing(repo):
    fake = FakeGit(repo, remote=OLD, behind="0")
    state, restart = install(repo, fake, restart=True)
    assert state == "up_to_date"
    assert not any(g[0] == "reset" for g in fake.git_calls())
    restart.assert_not_called()


def test_install_pip_failure_does_not_restart(repo):
    state, restart = install(repo, FakeGit(repo, pip_rc=1), restart=True)
    assert state == "requirements_failed"
    restart.assert_not_called()


def test_install_reset_failure_keeps_user_file(repo):
    state, restart = install(repo, FakeGit(repo, reset_rc=1), restart=True)
    assert state == "error"
    assert (repo / "config" / "sequences.xml").read_text() == "<mine/>"
    restart.assert_not_called()


def test_install_releases_lock(repo):
    assert PlatformRasp.update_lock.acquire(blocking=False)
    run_with(FakeGit(repo, fetch_rc=128), PlatformRasp._run_update)
    assert PlatformRasp.update_lock.acquire(blocking=False)
    PlatformRasp.update_lock.release()


def test_start_update_twice_is_refused(repo):
    assert PlatformRasp.update_lock.acquire(blocking=False)
    try:
        assert PlatformRasp.start_update(restart=True) is False
    finally:
        PlatformRasp.update_lock.release()


def test_update_checker_starts_only_once():
    PlatformRasp._checker_started = False
    with patch("lib.platform.threading.Thread") as thread:
        assert PlatformRasp.start_update_checker() is True
        assert PlatformRasp.start_update_checker() is False
    assert thread.call_count == 1
    assert thread.return_value.start.call_count == 1
    PlatformRasp._checker_started = False


def test_null_platform_checker_is_harmless():
    from lib.platform import PlatformNull
    PlatformNull().start_update_checker()  # no thread, no error
