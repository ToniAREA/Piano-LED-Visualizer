"""The piano as a music player: lib/jukebox.py, /touch/api/player and the lists."""
import time
import types

import mido
import pytest

from lib import jukebox as jb, song_preview
from touch_harness import make_client


def _song(path, note, count=3, gap=48):
    mid = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    for _ in range(count):
        track.append(mido.Message("note_on", note=note, velocity=100, time=0))
        track.append(mido.Message("note_off", note=note, time=gap))
    mid.save(path)


@pytest.fixture
def env(tmp_path, monkeypatch):
    from webinterface import webinterface
    monkeypatch.setattr(jb, "GAP", 0.02)
    songs = tmp_path / "Songs"
    songs.mkdir()
    for k, name in enumerate(("a.mid", "b.mid", "c.mid")):
        _song(songs / name, 60 + k)
    _song(songs / "long.mid", 80, count=100)
    (songs / "catalog.json").write_text('{"version": 1, "songs": ['
        '{"file": "a.mid", "genre": "Navidad"}, {"file": "b.mid", "genre": "Navidad"},'
        '{"file": "c.mid", "genre": "Navidad"}, {"file": "long.mid", "genre": "Misterio"}]}', encoding="utf-8")
    webinterface.config["PLV_SONGS_DIR"] = str(songs)
    client, state = make_client(str(tmp_path))
    sent, before = [], getattr(state, "midiports", None)
    state.midiports = types.SimpleNamespace(playport=types.SimpleNamespace(send=sent.append))

    def post(url, **body):
        r = client.post(url, json=body)
        return r.status_code, r.get_json()

    yield types.SimpleNamespace(
        client=client, state=state, songs=songs, pm=state.profile_manager,
        on=lambda: [m.note for m in sent if m.type == "note_on"], sent=sent,
        player=lambda **b: post("/touch/api/player", **b), lists=lambda **b: post("/touch/api/playlists", **b),
        now=lambda: client.get("/touch/api/player").get_json()["now"])
    jb.jukebox.stop()
    song_preview.stop()
    state.midiports = before
    webinterface.config.pop("PLV_SONGS_DIR", None)


def _until(ok, seconds=4):
    end = time.monotonic() + seconds
    while not ok():
        assert time.monotonic() < end, "timeout"
        time.sleep(0.01)


XMAS = {"kind": "genre", "value": "Navidad"}
LONG = {"kind": "genre", "value": "Misterio"}


def test_a_genre_plays_in_order_and_ends(env):
    assert env.player(action="play", source=XMAS, repeat=False)[1]["now"]["count"] == 3
    _until(lambda: env.now() is None)
    assert env.on() == [60] * 3 + [61] * 3 + [62] * 3


def test_repeat_starts_again_and_a_chosen_song_goes_first(env):
    env.player(action="play", source=XMAS, song="c.mid")
    _until(lambda: len(env.on()) >= 6)
    assert env.on()[:6] == [62] * 3 + [60] * 3


def test_shuffle_plays_every_song_once(env):
    env.player(action="play", source=XMAS, song="b.mid", shuffle=True, repeat=False)
    _until(lambda: env.now() is None)
    assert env.on()[:3] == [61] * 3 and sorted(env.on()) == [60] * 3 + [61] * 3 + [62] * 3


def test_pause_resume_next_and_stop(env):
    env.player(action="play", source=LONG)
    _until(lambda: len(env.on()) >= 2)
    assert env.player(action="pause")[1]["now"]["paused"] is True
    time.sleep(0.15)
    count = len(env.on())
    assert env.sent[-1].type != "note_on"                      # nothing is left sounding
    time.sleep(0.2)
    assert len(env.on()) == count
    env.player(action="resume")
    _until(lambda: len(env.on()) > count + 1)
    env.player(action="play", source=XMAS)
    env.player(action="next")
    _until(lambda: 61 in env.on())
    assert env.player(action="stop")[1]["now"] is None
    assert env.player(action="next") == (409, {"success": False, "error": "not_playing"})


def test_shuffle_on_and_off_keep_the_song_that_sounds(env):
    env.player(action="play", source={"kind": "all"}, song="long.mid")
    now = env.player(action="shuffle", on=True)[1]["now"]
    assert (now["song"], now["at"], now["shuffle"]) == ("long.mid", 1, True)
    now = env.player(action="shuffle", on=False)[1]["now"]
    assert (now["song"], now["at"]) == ("long.mid", 4)


def test_practising_or_listening_from_the_list_ends_it(env):
    env.player(action="play", source=LONG)
    env.state.learning.is_started_midi = True
    _until(lambda: env.now() is None)
    assert env.player(action="play", source=LONG)[1]["error"] == "busy"
    env.state.learning.is_started_midi = False
    env.player(action="play", source=LONG)
    env.client.post("/touch/api/preview", json={"song": "a.mid"})
    assert env.now() is None and song_preview.playing() == "a.mid"


def test_a_damaged_song_is_skipped_and_all_damaged_ends(env):
    (env.songs / "a.mid").write_bytes(b"nothing")
    env.player(action="play", source=XMAS, repeat=False)
    _until(lambda: env.now() is None)
    assert env.on() == [61] * 3 + [62] * 3
    for n in "bc":
        (env.songs / f"{n}.mid").write_bytes(b"nothing")
    env.player(action="play", source=XMAS)
    _until(lambda: env.now() is None)


def test_what_cannot_be_asked(env):
    assert env.player(action="play", source={"kind": "genre", "value": "Clásica"})[1]["error"] == "no_songs"
    assert env.player(action="play", source=XMAS, song="long.mid")[1]["error"] == "invalid_song"
    assert env.player(action="play")[0] == 400 and env.player(action="x")[0] == 400
    assert env.player(action="shuffle", on=1)[0] == 400
    env.state.midiports.playport = None
    assert env.player(action="play", source=XMAS)[1]["error"] == "no_piano"


def test_lists(env):
    _, made = env.lists(action="save", name="  Mi   lista ")
    lid = made["id"]
    env.lists(action="add", id=lid, song="c.mid")
    env.lists(action="add", id=lid, song="a.mid")
    _, body = env.lists(action="add", id=lid, song="a.mid")
    assert body["lists"] == [{"id": lid, "name": "Mi lista", "songs": ["c.mid", "a.mid"]}]
    assert env.lists(action="save", name="mi LISTA")[1]["error"] == "list_exists"
    assert env.lists(action="save", name="x" * 21)[1]["error"] == "too_long"
    assert env.lists(action="add", id=lid, song="../x")[1]["error"] == "invalid_song"
    assert env.lists(action="add", id=99, song="a.mid")[1]["error"] == "no_list"
    env.player(action="play", source={"kind": "list", "value": lid}, repeat=False)
    _until(lambda: env.now() is None)
    assert env.on() == [62] * 3 + [60] * 3
    env.pm.rename_song("a.mid", "z.mid")
    env.pm.forget_song("c.mid")
    assert env.pm.get_playlists()[0]["songs"] == ["z.mid"]
    assert env.lists(action="delete", id=lid)[1]["lists"] == []


def test_page_and_its_song_list(env):
    assert env.client.get("/touch/reproductor").status_code == 302       # no PIN yet
    env.state.admin_auth.set_first_pin("1234")
    html = env.client.get("/touch/reproductor").get_data(as_text=True)
    assert "playerPage(" in html and "x-html" not in html
    assert 'href="/touch/reproductor"' in env.client.get("/touch").get_data(as_text=True)
    data = env.client.get("/touch/api/player/songs").get_json()
    assert len(data["songs"]) == 4 and set(data["genres"]) == {"Navidad", "Misterio"} and data["lists"] == []
