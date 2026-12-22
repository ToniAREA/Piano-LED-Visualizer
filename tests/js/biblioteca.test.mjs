// Tests for webinterface/static/touch/biblioteca.js (run with `node --test tests/js/`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { existsSync } from "node:fs";

const require = createRequire(import.meta.url);
const L = require("../../webinterface/static/touch/biblioteca.js");
const song = (o) => Object.assign({ file: "a.mid", title: "A", composer: null, genre: "Clásica", level: null,
  hands: null, section: "repertorio", lesson: null }, o);
const none = { title: "", composer: "", genre: "", section: "", level: "", hands: "", lesson: "" };

test("sorted: Spanish order, missing values last both ways", () => {
  const list = [song({ title: "Zorro" }), song({ title: "Álamo", level: 2 }), song({ title: "Barco", level: 1 })];
  const titles = (key, down) => L.sorted(list, key, down).map((s) => s.title);
  assert.deepEqual(titles("title", false), ["Álamo", "Barco", "Zorro"]);
  assert.deepEqual(titles("level", false), ["Barco", "Álamo", "Zorro"]);
  assert.deepEqual(titles("level", true), ["Álamo", "Barco", "Zorro"]);
});

test("changes: several songs only get the chosen fields", () => {
  assert.deepEqual(L.changes(song(), none, false), {});
  assert.deepEqual(L.changes(song({ level: 3 }), { ...none, level: "none", genre: "Navidad" }, false),
    { genre: "Navidad", level: null });
});

test("changes: one song, only what is different", () => {
  const form = { title: " A ", composer: "", genre: "Clásica", section: "curso", level: "2", hands: "none", lesson: "7" };
  assert.deepEqual(L.changes(song(), form, true), { section: "curso", level: 2, lesson: 7 });
});

test("sampleOf: every key has a recording at most one semitone away", () => {
  assert.deepEqual(L.sampleOf(60), { midi: 60, name: "C4" });
  assert.deepEqual(L.sampleOf(21), { midi: 21, name: "A0" });
  assert.deepEqual(L.sampleOf(108), { midi: 108, name: "C8" });
  for (let n = 21; n <= 108; n++) {
    const s = L.sampleOf(n);
    assert.ok(Math.abs(s.midi - n) <= 1 && existsSync(new URL(`../../webinterface/static/touch/piano/${s.name}.mp3`, import.meta.url)));
  }
});
