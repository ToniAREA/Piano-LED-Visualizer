// Pure-function tests for webinterface/static/touch/practice.js (run with `node --test tests/js/`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const P = require("../../webinterface/static/touch/practice.js");

test("clampTempo keeps the engine value, only bounded", () => {
  assert.equal(P.clampTempo(75), 75);
  assert.equal(P.clampTempo(5), 10);
  assert.equal(P.clampTempo(250), 200);
  assert.equal(P.clampTempo("x"), 100);
});

test("stepTempo lands on multiples of 10 within 10-200", () => {
  assert.equal(P.stepTempo(75, 1), 80);
  assert.equal(P.stepTempo(75, -1), 70);
  assert.equal(P.stepTempo(80, 1), 90);
  assert.equal(P.stepTempo(80, -1), 70);
  assert.equal(P.stepTempo(10, -1), 10);
  assert.equal(P.stepTempo(200, 1), 200);
});

test("rangeText and durationText", () => {
  assert.equal(P.rangeText(0, 100), "Toda la canción");
  assert.equal(P.rangeText(12.4, 80), "Del 12 % al 80 %");
  assert.equal(P.durationText(155), "2:35");
  assert.equal(P.durationText(0), "");
});

test("lessonPassed: curso, mode 0, >= 2 stars, whole song, all its hands", () => {
  const run = (o) => Object.assign({ lesson: true, lessonHands: 2, practice: 0, hands: 0, start: 0, end: 100,
    stars: 2 }, o);
  const ok = (o) => P.lessonPassed(run(o));
  assert.equal(ok({}), true);
  assert.equal(ok({ stars: 3 }), true);
  assert.equal(ok({ stars: 1 }), false);
  assert.equal(ok({ practice: 1, stars: 3 }), false);
  assert.equal(ok({ practice: 2, stars: 3 }), false);
  assert.equal(ok({ lesson: false }), false);
  assert.equal(ok({ lesson: undefined }), false);
  // Range: only the whole song.
  assert.equal(ok({ start: 10 }), false);
  assert.equal(ok({ end: 90 }), false);
  assert.equal(ok({ start: 10, end: 90 }), false);
  // Hands: «Ambas» always; «Derecha» only for a one-handed lesson; «Izquierda» never.
  assert.equal(ok({ hands: 1 }), false);
  assert.equal(ok({ hands: 2 }), false);
  assert.equal(ok({ lessonHands: 1, hands: 0 }), true);
  assert.equal(ok({ moved: true }), false);
  assert.equal(ok({ lessonHands: 1, hands: 1 }), true);
  assert.equal(ok({ lessonHands: 1, hands: 2 }), false);
  assert.equal(ok({ lessonHands: null, hands: 1 }), false);
  assert.equal(P.lessonPassed(undefined), false);
});
