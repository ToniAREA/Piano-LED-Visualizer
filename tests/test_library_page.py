"""The library page for a computer: address, downloads and its page."""
import io
import zipfile

import pytest

from lib import net_address
from test_song_admin import MIDI, _login, _song, env  # noqa: F401  (env is a fixture)

URL = "/touch/api/admin/songs/download"


def test_download_one_and_many(env):  # noqa: F811
    client, st = env
    _song(st, "Canción ñ.mid")
    _song(st, "b.mid", MIDI + b"x")
    assert client.post(URL, json={"songs": ["b.mid"]}).status_code == 403
    _login(client, st)
    one = client.post(URL, json={"songs": ["Canción ñ.mid"]})
    assert one.data == MIDI and "attachment" in one.headers["Content-Disposition"]
    many = client.post(URL, json={"songs": ["Canción ñ.mid", "b.mid"]})
    with zipfile.ZipFile(io.BytesIO(many.data)) as z:
        assert sorted(z.namelist()) == ["Canción ñ.mid", "b.mid"] and z.read("b.mid") == MIDI + b"x"


@pytest.mark.parametrize("songs,status", [
    ([], 400), (None, 400), ("a.mid", 400), ([1], 400), ([["a.mid"]], 400), (["../outside/x.mid"], 400),
    (["catalog.json"], 400), (["no.mid"], 404), (["a.mid"] * 1001, 400)])
def test_download_refuses(env, songs, status):  # noqa: F811
    client, st = env
    _login(client, st)
    (st.outside / "x.mid").write_bytes(MIDI)
    assert client.post(URL, json={"songs": songs}).status_code == status


def test_address(env, monkeypatch):  # noqa: F811
    client, st = env
    assert client.get("/touch/api/admin/address").status_code == 403
    _login(client, st)
    monkeypatch.setattr(net_address, "local_ip", lambda: "192.168.1.7")
    assert client.get("/touch/api/admin/address").get_json()["url"] == "http://192.168.1.7/biblioteca"
    monkeypatch.setattr(net_address, "local_ip", lambda: None)
    assert client.get("/touch/api/admin/address").get_json()["url"] is None


def test_page(env):  # noqa: F811
    client, st = env
    assert client.get("/biblioteca").status_code == 302       # no PIN yet
    st.admin_auth.set_first_pin("4826")
    _song(st, "secreto.mid")
    page = client.get("/biblioteca")
    assert page.status_code == 200 and b"libraryPage" in page.data and b"secreto" not in page.data


def test_settings_go_back_to_the_library_only_on_a_computer(env):  # noqa: F811
    client, st = env
    st.admin_auth.set_first_pin("4826")
    pi = client.get("/touch/admin").data.decode()
    pc = client.get("/touch/admin", environ_overrides={"REMOTE_ADDR": "192.168.1.20"}).data.decode()
    assert "/touch/admin/canciones" in pi and 'href="/biblioteca"' not in pi and "openQr()" in pi and "openQr()" not in pc
    assert pc.count('href="/biblioteca"') == 2 and "/touch/admin/canciones" not in pc
    for page in (pi, pc):
        assert "/touch/admin/tira" in page and "/touch/admin/sistema" in page


def test_backup_has_the_data_but_no_secrets(env, tmp_path, monkeypatch):  # noqa: F811
    import sqlite3
    client, st = env
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config" / "presets").mkdir(parents=True)
    (tmp_path / "config" / "settings.xml").write_text("<s><hotspot_password>claveprueba</hotspot_password><tempo>90</tempo></s>")
    (tmp_path / "config" / "presets" / "p.xml").write_text("<p/>")
    _song(st, "a.mid")
    (st.songs / "catalog.json").write_text('{"songs": []}')
    st.profile_manager.create_profile("Toni")
    assert client.post("/touch/api/admin/backup").status_code == 403
    _login(client, st)
    res = client.post("/touch/api/admin/backup")
    with zipfile.ZipFile(io.BytesIO(res.data)) as z:
        assert sorted(z.namelist()) == ["LEEME.txt", "Songs/a.mid", "Songs/catalog.json", "config/presets/p.xml",
                                        "config/settings.xml", "data/profiles.db"]
        settings = z.read("config/settings.xml").decode()
        assert "claveprueba" not in settings and "<tempo>90</tempo>" in settings
        (tmp_path / "copy.db").write_bytes(z.read("data/profiles.db"))
    with sqlite3.connect(tmp_path / "copy.db") as db:
        assert db.execute("SELECT name FROM profiles").fetchall() == [("Toni",)]


def test_address_comes_with_its_qr(env, monkeypatch):  # noqa: F811
    from lib import net_address, qr
    client, st = env
    _login(client, st)
    monkeypatch.setattr(net_address, "local_ip", lambda *a: "192.168.1.9")
    data = client.get("/touch/api/admin/address").get_json()
    assert (data["qr"]["size"], data["qr"]["path"]) == qr.svg_path(data["url"])
    monkeypatch.setattr(net_address, "local_ip", lambda *a: None)
    assert client.get("/touch/api/admin/address").get_json()["qr"] is None
