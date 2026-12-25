// Tests for the music player page (webinterface/static/touch/player.js).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const P = require("../../webinterface/static/touch/player.js");
const SONGS = [{ file: "a", title: "A", genre: "Navidad" }, { file: "b", title: "B", genre: "Pop" },
  { file: "l", title: "L", genre: "Pop", lesson: true }];
const LISTS = [{ id: 3, name: "Cena", songs: ["l", "gone", "a"] }];

test("sources: the lists first, then everything without the lessons, then the genres", () => {
  assert.deepEqual(P.sourcesOf(SONGS, ["Navidad", "Pop"], LISTS).map((s) => [s.key, s.count]),
    [["list:3", 3], ["all", 2], ["genre:Navidad", 1], ["genre:Pop", 1]]);
  assert.deepEqual(P.songsOf({ kind: "list", value: 3 }, SONGS, LISTS).map((s) => s.file), ["l", "a"]);
  assert.deepEqual(P.songsOf({ kind: "genre", value: "Pop" }, SONGS, LISTS).map((s) => s.file), ["b"]);
});

test("play sends the source, the song and the switches; the answer is shown", async () => {
  const sent = [];
  globalThis.window = { Touch: { toast() {}, errorText: (c) => c, api: (path, body) => { sent.push(body);
    return Promise.resolve({ ok: true, data: { now: { song: "a", paused: false, shuffle: true, repeat: true } } }); } } };
  const page = P.playerPage({ volume: 40 });
  page.songs = SONGS; page.genres = ["Navidad", "Pop"]; page.setLists(LISTS);
  page.pick("genre:Navidad");
  page.turn("shuffle");                       // nothing sounds yet: only remembered
  await page.play("a");
  assert.deepEqual(sent, [{ action: "play", source: { kind: "genre", value: "Navidad" }, song: "a", shuffle: true, repeat: true }]);
  assert.equal(page.nowTitle(), "A");
  await page.toggle();
  assert.equal(sent[1].action, "pause");
  page.setLists([]); page.picked = "list:3"; page.setLists([]);
  assert.equal(page.picked, "all");           // the chosen list was deleted
});
