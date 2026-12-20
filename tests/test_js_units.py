"""Run the JavaScript unit tests (tests/js/*.test.mjs) with Node's built-in test runner."""
import glob
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_staff_js():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node no instalado")
    # Files are listed explicitly: recent Node versions no longer expand a directory
    # argument, and Node 18 does not expand globs.
    files = sorted(glob.glob(os.path.join(ROOT, "tests", "js", "*.test.mjs")))
    assert files, "no hay tests en tests/js"
    result = subprocess.run([node, "--test", *files], cwd=ROOT, capture_output=True,
                            text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
