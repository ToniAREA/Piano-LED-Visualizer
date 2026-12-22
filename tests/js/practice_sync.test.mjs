// Pure functions of the live practice view (webinterface/static/touch/practice.js):
// position prediction, smoothing, hit judgement, stars and the keys to light.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const P = require("../../webinterface/static/touch/practice.js");

const close = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) < eps, `${a} != ${b}`);

// Two hands: R plays at 0, 1, 2, 3 s; L plays a chord with R at 2 s.
const NOTES = [
  { t: 0.0, d: 0.5, n: 60, h: "R", i: 0 },
  { t: 1.0, d: 0.5, n: 62, h: "R", i: 2 },
  { t: 2.0, d: 0.5, n: 64, h: "R", i: 4 },
  { t: 2.01, d: 0.5, n: 48, h: "L", i: 5 },
  { t: 3.0, d: 0.5, n: 65, h: "R", i: 8 },
];

test("predictPos: not running gives pos", () => {
  const st = { pos: 1.5, tempo: 100, practice: 2, running: false, receivedAtMs: 0, idx: 4 };
  assert.equal(P.predictPos(st, 5000, NOTES), 1.5);
});

test("predictPos: mode 0 waits at the next note", () => {
  const st = { pos: 1.5, tempo: 100, practice: 0, running: true, receivedAtMs: 1000, idx: 4 };
  close(P.predictPos(st, 1250, NOTES), 1.75);
  close(P.predictPos(st, 6000, NOTES), 2.0);   // 5 s later it is still on the note
});

test("predictPos: modes 1 and 2 follow the tempo without a limit", () => {
  const st = { pos: 1.5, tempo: 50, practice: 1, running: true, receivedAtMs: 0, idx: 4 };
  close(P.predictPos(st, 1000, NOTES), 2.0);   // 0.5 s per second at 50 %
  close(P.predictPos(st, 5000, NOTES), 4.0);
  close(P.predictPos(Object.assign({}, st, { practice: 2, tempo: 100 }), 2000, NOTES), 3.5);
});

test("smooth: exponential approach, jumps beyond 2 s", () => {
  close(P.smooth(0, 1, 120), 1 - Math.exp(-1));
  close(P.smooth(0, 1, 0), 0);
  assert.equal(P.smooth(0, 2.5, 16), 2.5);
  assert.equal(P.smooth(10, 7.9, 16), 7.9);
  assert.ok(P.smooth(0, 1, 16) > 0 && P.smooth(0, 1, 16) < 0.2);
});

test("judgeHit uses the 200-point base", () => {
  assert.equal(P.judgeHit(200), "perfect");
  assert.equal(P.judgeHit(180), "perfect");
  assert.equal(P.judgeHit(179), "almost");
  assert.equal(P.judgeHit(1), "almost");
  assert.equal(P.judgeHit(0), null);
  assert.equal(P.judgeHit(-50), null);
});

test("stars from the accuracy", () => {
  assert.equal(P.stars(0, 0), 1);
  assert.equal(P.stars(95, 5), 3);
  assert.equal(P.stars(94, 6), 2);
  assert.equal(P.stars(80, 20), 2);
  assert.equal(P.stars(79, 21), 1);
  assert.equal(P.stars(10, 0), 3);
});

test("expectedKeys: next onset group from idx, by hand", () => {
  assert.deepEqual([...P.expectedKeys(NOTES, 0, 0)], [60]);
  assert.deepEqual([...P.expectedKeys(NOTES, 3, 0)].sort(), [48, 64]);   // 2.0 and 2.01 together
  assert.deepEqual([...P.expectedKeys(NOTES, 3, 1)], [64]);
  assert.deepEqual([...P.expectedKeys(NOTES, 3, 2)], [48]);
  assert.deepEqual([...P.expectedKeys(NOTES, 5, 0)], [48]);              // from idx on only
  assert.equal(P.expectedKeys(NOTES, 9, 0).size, 0);
  assert.equal(P.expectedKeys([{ t: 0, d: 1, n: 60, h: null, i: 0 }], 0, 1).size, 0);
});

test("engineCursor: modes 1/2 sit between the last played note and the next one", () => {
  // The engine counts a message before sleeping towards it: idx - 1 is still to come.
  const c = P.engineCursor(NOTES, 5, 2, 0);      // i <= 3 played (last at 1.0); i = 4 next
  assert.equal(c.idx, 4);
  close(c.lo, 1.0);
  close(c.hi, 2.0);
  const start = P.engineCursor(NOTES, 0, 2, 0);
  assert.equal(start.lo, -Infinity);
  close(start.hi, 0);
});

test("engineCursor: mode 0 waits with the pending group on the line", () => {
  // idx 6: the notes up to i 4 are lit and waited for (the 2.0 chord); the previous at 1.0.
  const c = P.engineCursor(NOTES, 6, 0, 0);
  assert.equal(c.idx, 4);
  close(c.hi, 2.0);
  close(c.lo, 1.0);
  assert.equal(c.done, 3);                        // everything before the waited group is played
  // Right hand only: the left note does not hold the strip.
  const r = P.engineCursor(NOTES, 7, 0, 1);
  assert.equal(r.idx, 4);
  close(r.hi, 2.0);
  // Before anything is lit: towards the first note.
  const first = P.engineCursor(NOTES, 1, 0, 0);
  close(first.hi, 0);
  assert.equal(first.idx, 0);
});

test("retarget: catch up, hold at the next note and resume", () => {
  const a0 = { pos: -1, receivedAtMs: 0, tempo: 100, practice: 2, running: true, idx: 0, hi: 0 };
  // 1.5 s later the clock would be at 0.5, but the first note (hi 0) is not played yet: hold.
  const held = P.retarget(a0, { idx: 0, lo: -Infinity, hi: 0 }, 100, 1500, NOTES);
  assert.equal(held.running, false);
  assert.equal(P.predictPos(held, 3000, NOTES), 0);
  // The note is played: the clock runs again from where it held.
  const moving = P.retarget(held, { idx: 2, lo: 0, hi: 1 }, 100, 1600, NOTES);
  assert.equal(moving.running, true);
  close(P.predictPos(moving, 2100, NOTES), 0.5);
  // The engine is ahead (lo beyond the clock): jump to it.
  const ahead = P.retarget(moving, { idx: 8, lo: 2.01, hi: 3 }, 100, 1700, NOTES);
  close(ahead.pos, 2.01);
  // A tempo change keeps the position and changes the speed.
  const slow = P.retarget(ahead, { idx: 8, lo: 2.01, hi: 3 }, 50, 2200, NOTES);
  close(slow.pos, 2.51);
  close(P.predictPos(slow, 2700, NOTES), 2.76);
  // Inside the bounds with the same tempo: the anchor is kept (no jitter).
  assert.equal(P.retarget(slow, { idx: 8, lo: 2.01, hi: 3 }, 50, 2300, NOTES), slow);
});

test("keyboardRange: all 88 keys when they fit, else the song range (2 octaves min)", () => {
  assert.deepEqual(P.keyboardRange(800, 60, 72), { lo: 21, hi: 108 });
  const narrow = P.keyboardRange(300, 60, 64);
  assert.ok(narrow.lo <= 60 && narrow.hi >= 64);
  assert.ok(narrow.hi - narrow.lo >= 24);
  const wide = P.keyboardRange(300, 40, 90);
  assert.ok(wide.lo <= 40 && wide.hi >= 90);
});

test("perNoteScore undoes the combo multiplier and splits a chord", () => {
  assert.equal(P.perNoteScore(200, 3, 4), 200);
  assert.equal(P.perNoteScore(400, 12, 13), 200);      // ×2 from combo 10
  assert.equal(P.perNoteScore(360, 9, 10), 360);       // the hit that reaches 10 still ×1
  assert.equal(P.perNoteScore(540, 0, 3), 180);        // three notes in one poll
  assert.equal(P.judgeHit(P.perNoteScore(380, 15, 16)), "perfect");
});

test("the live view module is re-exported by practice.js", () => {
  const live = require("../../webinterface/static/touch/practice_live.js");
  for (const name of ["predictPos", "createLive", "engineCursor", "mistakesTotal"]) {
    assert.equal(P[name], live[name], name);
  }
  assert.equal(P.mistakesTotal({ mistakes: [1, 2], mistakes_total: 80 }), 80);   // the list stops at 50
  assert.equal(P.mistakesTotal({ mistakes: [1, 2] }), 2);
});

test("sectionTimes: a flag only where the section does not reach the end of the song", () => {
  const notes = [0, 1, 2, 3].map((t) => ({ i: t * 2, t, n: 60 + t, h: "R" }));
  assert.deepEqual(P.sectionTimes(notes, 0, 8), { start: null, end: null });
  assert.deepEqual(P.sectionTimes(notes, 2, 6), { start: 1, end: 2 });
  assert.deepEqual(P.sectionTimes(notes, 4, 8), { start: 2, end: null });
});
