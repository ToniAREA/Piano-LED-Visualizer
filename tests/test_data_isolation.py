"""Tests never write to the repository's real data/ (tests/conftest.py sets PLV_DATA_DIR)."""
import os

from touch_harness import ROOT

REPO_DATA = os.path.realpath(os.path.join(ROOT, "data"))


def _inside_repo_data(path):
    path = os.path.realpath(path)
    return path == REPO_DATA or path.startswith(REPO_DATA + os.sep)


def test_profile_db_is_not_in_repo_data():
    import webinterface
    from webinterface import app_state
    assert os.environ.get("PLV_DATA_DIR")
    assert not _inside_repo_data(webinterface.DATA_DIR)
    assert not _inside_repo_data(app_state.profile_manager.db_path)
    assert os.path.isabs(app_state.profile_manager.db_path)
