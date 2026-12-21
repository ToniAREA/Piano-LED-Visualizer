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

test("lessonPassed: only a curso lesson, in mode 0 («Esperar mis notas»), with >= 2 stars", () => {
  assert.equal(P.lessonPassed(true, 0, 2), true);
  assert.equal(P.lessonPassed(true, 0, 3), true);
  assert.equal(P.lessonPassed(true, 0, 1), false);
  assert.equal(P.lessonPassed(true, 1, 3), false);
  assert.equal(P.lessonPassed(true, 2, 3), false);
  assert.equal(P.lessonPassed(false, 0, 3), false);
  assert.equal(P.lessonPassed(undefined, 0, 3), false);
});
