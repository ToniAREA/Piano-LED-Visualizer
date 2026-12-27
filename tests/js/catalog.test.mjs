// Pure-function tests for webinterface/static/touch/catalog.js (run with `node --test tests/js/`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const C = require("../../webinterface/static/touch/catalog.js");

const view = (o) => Object.assign({ tab: "all", genre: null, level: null, hands: null, query: "" }, o);
const song = (o) => {
  const s = Object.assign({ title: "", composer: null, genre: "Sin clasificar", level: null, hands: null,
    section: "repertorio", favorite: false }, o);
  s._key = C.fold(s.title + " " + (s.composer || ""));
  return s;
};

test("search ignores case and accents in title and composer", () => {
  const songs = [song({ title: "Für Elise", composer: "Beethoven" }), song({ title: "Canción", composer: "Álvarez" })];
  assert.deepEqual(C.filterSongs(songs, view({ query: "FUR" })).map((s) => s.title), ["Für Elise"]);
  assert.deepEqual(C.filterSongs(songs, view({ query: "alvarez" })).map((s) => s.title), ["Canción"]);
  assert.deepEqual(C.filterSongs(songs, view({ query: "cancion" })).map((s) => s.title), ["Canción"]);
});

test("tabs and filters combine", () => {
  const songs = [
    song({ title: "A", favorite: true, level: 3, hands: 2, genre: "Clásica" }),
    song({ title: "B", level: 3, hands: 1, genre: "Clásica" }),
    song({ title: "C", section: "curso", level: 1, hands: 1 }),
  ];
  const titles = (v) => C.filterSongs(songs, view(v)).map((s) => s.title);
  assert.deepEqual(titles({ tab: "fav" }), ["A"]);
  assert.deepEqual(titles({ tab: "course" }), ["C"]);
  assert.deepEqual(titles({ level: 3, hands: 1 }), ["B"]);
  assert.deepEqual(titles({ genre: "Clásica", hands: 2 }), ["A"]);
});

test("empty message names every active filter", () => {
  assert.equal(C.emptyMessage(view({ level: 3, hands: 2 }), 10), "Ninguna canción de nivel ★ 3 a dos manos.");
  assert.equal(C.emptyMessage(view({ genre: "Clásica", hands: 1 }), 10), "Ninguna canción de «Clásica» a una mano.");
  assert.equal(C.emptyMessage(view({ genre: "Sin clasificar" }), 10), "Ninguna canción sin clasificar.");
  assert.equal(C.emptyMessage(view({ query: "xyz", level: 5 }), 10), "Ninguna canción con «xyz» de nivel ★ 5.");
  assert.equal(C.emptyMessage(view({ tab: "fav", level: 2 }), 10), "Ninguna favorita de nivel ★ 2.");
  assert.equal(C.emptyMessage(view({ tab: "course", hands: 2 }), 10), "Ninguna lección a dos manos.");
});

test("empty message without filters depends on the tab", () => {
  assert.equal(C.emptyMessage(view({ tab: "fav" }), 10), "Aún no tienes favoritas. Toca ♡ en una canción.");
  assert.equal(C.emptyMessage(view({}), 0), "Aún no hay canciones. Pide a un adulto que suba alguna.");
});

test("lessonState: ✓ on passed lessons, «Siguiente» on next_lesson, nothing else", () => {
  const next = "L2.mid";
  assert.equal(C.lessonState(song({ file: "L1.mid", section: "curso", lesson_stars: 2 }), next), "done");
  assert.equal(C.lessonState(song({ file: "L2.mid", section: "curso", lesson_stars: null }), next), "next");
  assert.equal(C.lessonState(song({ file: "L3.mid", section: "curso", lesson_stars: null }), next), "");
  assert.equal(C.lessonState(song({ file: "L3.mid", section: "curso", lesson_stars: null }), null), "");
  assert.equal(C.lessonState(song({ file: "L2.mid", section: "repertorio" }), next), "");
  // 1 star is stored but is not a pass: no ✓ (and it can still be «Siguiente»).
  assert.equal(C.lessonState(song({ file: "L3.mid", section: "curso", lesson_stars: 1 }), next), "");
  assert.equal(C.lessonState(song({ file: "L2.mid", section: "curso", lesson_stars: 1 }), next), "next");
});

test("sortSongs: by level as they come, by title, and the last added first", () => {
  const songs = [song({ title: "Zeta", added: 10 }), song({ title: "Álamo", added: 10 }), song({ title: "Mar", added: 30 })];
  const titles = (sort, tab) => C.sortSongs(songs, sort, tab || "all").map((s) => s.title);
  assert.deepEqual(titles("level"), ["Zeta", "Álamo", "Mar"]);
  assert.deepEqual(titles("title"), ["Álamo", "Mar", "Zeta"]);
  assert.deepEqual(titles("added"), ["Mar", "Álamo", "Zeta"]);   // same day: by title
  assert.deepEqual(titles("added", "course"), ["Zeta", "Álamo", "Mar"]);   // the lessons keep their order
  assert.equal(songs[0].title, "Zeta");
});
