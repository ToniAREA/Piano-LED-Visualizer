"""A copy of what the family would miss if the card failed: songs, users with their scores,
and settings. It leaves out the PIN, the session key and the hotspot password."""
import glob
import io
import os
import re
import sqlite3
import tempfile
import zipfile

from lib.song_admin import SHEET_EXTS
from lib.song_catalog import CATALOG_FILE

README = """Copia de seguridad de Piano LED

Songs/     canciones y catalog.json (titulos, generos, niveles)
data/      profiles.db: usuarios, favoritas, puntuaciones y curso
config/    ajustes de luces, tira LED y pantalla

No incluye el PIN ni la clave del punto de acceso.
Para recuperarla: con el programa parado, copia estas carpetas sobre las de
/home/Piano-LED-Visualizer en el equipo y reinicialo.
"""


def _database(path):
    """The database as bytes, consistent even if somebody is playing."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "profiles.db")
        source, target = sqlite3.connect(path), sqlite3.connect(copy)
        try:
            source.backup(target)
        finally:
            source.close()
            target.close()
        with open(copy, "rb") as f:
            return f.read()


def _settings(path):
    with open(path, encoding="utf-8") as f:
        return re.sub(r"(<hotspot_password>)[^<]*", r"\1", f.read())


def make_backup(songs_dir, db_path, config_dir="config"):
    """The .zip as a BytesIO, at its start."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("LEEME.txt", README)
        for name in sorted(os.listdir(songs_dir)):
            path = os.path.join(songs_dir, name)
            if os.path.isfile(path) and not os.path.islink(path) and (
                    name == CATALOG_FILE or name.lower().endswith((".mid",) + SHEET_EXTS)):
                z.write(path, "Songs/" + name)
        z.writestr("data/profiles.db", _database(db_path))
        settings = os.path.join(config_dir, "settings.xml")
        if os.path.isfile(settings):
            z.writestr("config/settings.xml", _settings(settings))
        for path in [os.path.join(config_dir, "sequences.xml")] + glob.glob(os.path.join(config_dir, "presets", "*")):
            if os.path.isfile(path):
                z.write(path, "config/" + os.path.relpath(path, config_dir))
    out.seek(0)
    return out
