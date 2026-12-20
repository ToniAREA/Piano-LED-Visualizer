"""Test-wide setup: keep every test away from the repository's real data/.

PLV_DATA_DIR must be set before webinterface is imported (it creates profiles.db,
secret_key and admin.json at import time), so it is set here, at conftest load."""
import os
import tempfile

os.environ["PLV_DATA_DIR"] = tempfile.mkdtemp(prefix="plv-test-data-")
