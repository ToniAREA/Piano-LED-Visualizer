// Pure-function tests for webinterface/static/touch/staff.js (run with `node --test tests/js/`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const S = require("../../webinterface/static/touch/staff.js");

test("quantize picks the nearest figure", () => {
  assert.equal(S.quantize(0.5, 0.5).value, "q");
  assert.deepEqual(S.quantize(1.5, 0.5), { value: "h", dots: 1 });
  assert.equal(S.quantize(0.1, 0.5).value, "16");
  assert.deepEqual(S.quantize(2.0, 0.5), { value: "w", dots: 0 });
  assert.deepEqual(S.quantize(0.25, 0.5), { value: "8", dots: 0 });
  assert.deepEqual(S.quantize(0.75, 0.5), { value: "q", dots: 1 });
});

test("staffPos: diatonic step from the bottom line", () => {
  assert.equal(S.staffPos(64, "treble", null).step, 0);   // Mi4
  assert.equal(S.staffPos(77, "treble", null).step, 8);   // Fa5, top line
  assert.equal(S.staffPos(43, "bass", null).step, 0);     // Sol2
  assert.equal(S.staffPos(57, "bass", null).step, 8);     // La3
  assert.equal(S.staffPos(60, "treble", null).step, -2);  // Do4, first ledger below
  assert.equal(S.staffPos(60, "bass", null).step, 10);    // Do4, first ledger above
});

test("staffPos: accidentals follow the key signature", () => {
  assert.equal(S.staffPos(61, "treble", null).accidental, "#");
  assert.equal(S.staffPos(61, "treble", "F").accidental, "b");
  assert.equal(S.staffPos(66, "treble", "G").accidental, "");
  assert.equal(S.staffPos(70, "treble", "F").accidental, "");   // Sib is in the key
  assert.equal(S.staffPos(60, "treble", null).accidental, "");
  assert.equal(S.staffPos(61, "treble", "F").step, S.staffPos(62, "treble", "F").step);  // Reb on Re
});

test("staffPos: a natural cancels the key signature", () => {
  assert.equal(S.staffPos(65, "treble", "G").accidental, "n");
  assert.equal(S.staffPos(71, "treble", "F").accidental, "n");
});

test("clefFor uses the hand, then middle C", () => {
  assert.equal(S.clefFor({ n: 40, h: "R" }), "treble");
  assert.equal(S.clefFor({ n: 80, h: "L" }), "bass");
  assert.equal(S.clefFor({ n: 60, h: null }), "treble");
  assert.equal(S.clefFor({ n: 59, h: null }), "bass");
});

test("noteName in Spanish", () => {
  assert.equal(S.noteName(60, ""), "Do");
  assert.equal(S.noteName(61, "#"), "Do#");
  assert.equal(S.noteName(61, "b"), "Reb");
  assert.equal(S.noteName(67, ""), "Sol");
  assert.equal(S.noteName(70, "b"), "Sib");
  assert.equal(S.noteName(66, ""), "Fa#");
});

const SONG = { tempo_us: 500000, time_signature: [4, 4], key_sig: "C", duration: 4 };
const NOTES = [
  { t: 0, d: 0.5, n: 60, h: "R", i: 0 },
  { t: 0.5, d: 0.5, n: 64, h: "R", i: 1 },
  { t: 1.0, d: 1.0, n: 48, h: "L", i: 2 },
  { t: 3.0, d: 1.0, n: 72, h: null, i: 3 },
];

test("layout: x grows with t and the width covers the last note plus leadIn", () => {
  const r = S.layout(NOTES, SONG);
  const byI = new Map(r.items.map((it) => [it.i, it]));
  assert.equal(r.items.length, NOTES.length);
  assert.equal(byI.get(0).x, 400);
  assert.equal(byI.get(1).x, 400 + 0.5 * 160);
  assert.ok(byI.get(3).x > byI.get(2).x && byI.get(2).x > byI.get(1).x);
  assert.ok(r.width >= byI.get(3).x + 400);
  const custom = S.layout(NOTES, Object.assign({ pxPerSec: 100, leadIn: 50 }, SONG));
  assert.equal(custom.items.find((it) => it.i === 1).x, 100);
});

test("layout: items carry engraving data", () => {
  const r = S.layout(NOTES, SONG);
  const c4 = r.items.find((it) => it.i === 0);
  assert.equal(c4.clef, "treble");
  assert.equal(c4.value, "q");
  assert.equal(c4.name, "Do");
  assert.equal(c4.h, "R");
  assert.equal(c4.ledger.length, 1);          // middle C: one ledger line
  assert.equal(c4.ledger[0], c4.y);           // ... through the head
  assert.equal(c4.stemUp, true);
  const c5 = r.items.find((it) => it.i === 3);
  assert.equal(c5.clef, "treble");
  assert.equal(c5.stemUp, false);             // above the middle line
  assert.equal(c5.value, "h");
  assert.equal(r.items.find((it) => it.i === 2).clef, "bass");
  const b4 = S.layout([{ t: 0, d: 0.5, n: 71, h: "R", i: 9 }], SONG).items[0];
  assert.equal(b4.stemUp, false);             // middle line: stem down
});

test("layout: bar lines every measure", () => {
  const r = S.layout(NOTES, SONG);          // 4/4 at 120 bpm: one bar every 2 s
  assert.deepEqual(r.bars, [400 + 2 * 160]);
  const threeEight = S.layout(NOTES, Object.assign({}, SONG, { time_signature: [3, 8] }));
  assert.equal(threeEight.bars[0], 400 + 0.75 * 160);
});

test("layout: accidentals hold for the rest of the bar", () => {
  const notes = [
    { t: 0, d: 0.5, n: 66, h: "R", i: 0 },    // Fa#
    { t: 0.5, d: 0.5, n: 66, h: "R", i: 1 },  // Fa# again: no sign
    { t: 1.0, d: 0.5, n: 65, h: "R", i: 2 },  // Fa natural: natural sign
    { t: 2.5, d: 0.5, n: 66, h: "R", i: 3 },  // next bar: sharp again
  ];
  const acc = S.layout(notes, SONG).items.sort((a, b) => a.i - b.i).map((it) => it.accidental);
  assert.deepEqual(acc, ["#", "", "n", "#"]);
});

test("layout: notes of a chord share one stem", () => {
  const notes = [
    { t: 0, d: 0.5, n: 60, h: "R", i: 0 },
    { t: 0, d: 0.5, n: 64, h: "R", i: 1 },
    { t: 0, d: 0.5, n: 67, h: "R", i: 2 },
  ];
  const r = S.layout(notes, SONG);
  assert.equal(r.stems.length, 1);
  assert.deepEqual(r.stems[0].is.sort(), [0, 1, 2]);
});

test("layout: two voices a second apart do not overlap", () => {
  const notes = [
    { t: 0, d: 0.75, n: 61, h: "R", i: 0 },   // Do# negra con puntillo (voz inferior)
    { t: 0, d: 0.25, n: 63, h: "R", i: 1 },   // Re# corchea (voz superior)
  ];
  const r = S.layout(notes, SONG);
  const lower = r.items.find((it) => it.i === 0), upper = r.items.find((it) => it.i === 1);
  assert.equal(upper.stemUp, true);
  assert.equal(lower.stemUp, false);
  assert.ok(upper.dx > 0 && lower.dx === 0);
  assert.equal(r.stems.length, 2);
});

test("layout: bar lines come from song bars when given", () => {
  const song = Object.assign({}, SONG, { time_signature: [1, 8], bars: [0, 0.4, 1.6, 2.8] });
  const r = S.layout(NOTES, song);
  assert.deepEqual(r.bars, [400 + 0.4 * 160, 400 + 1.6 * 160, 400 + 2.8 * 160]);
  // Accidentals reset at the given bars, not at the time-signature ones.
  const notes = [
    { t: 0.5, d: 0.2, n: 66, h: "R", i: 0 },
    { t: 1.5, d: 0.2, n: 66, h: "R", i: 1 },   // same bar: no sign
    { t: 1.6, d: 0.2, n: 66, h: "R", i: 2 },   // next bar: sharp again
  ];
  const acc = S.layout(notes, song).items.sort((a, b) => a.i - b.i).map((it) => it.accidental);
  assert.deepEqual(acc, ["#", "", "#"]);
});

test("layout: figures follow the local beat after a tempo change", () => {
  // 4/4: two bars at 120 bpm (2 s each), then the tempo halves (bars of 4 s).
  const song = { tempo_us: 500000, time_signature: [4, 4], key_sig: "C", duration: 12,
    bars: [0, 2, 4, 8] };
  const notes = [
    { t: 0.0, d: 0.5, n: 60, h: "R", i: 0 },   // quarter at 120 bpm
    { t: 4.0, d: 1.0, n: 62, h: "R", i: 1 },   // quarter at 60 bpm
    { t: 8.0, d: 2.0, n: 64, h: "R", i: 2 },   // half at 60 bpm (last bar: same as before)
  ];
  const v = S.layout(notes, song).items.sort((a, b) => a.i - b.i).map((it) => it.value);
  assert.deepEqual(v, ["q", "q", "h"]);
  // Without bars the first tempo is the fallback.
  const flat = S.layout(notes, Object.assign({}, song, { bars: undefined, duration: 4 }));
  assert.deepEqual(flat.items.sort((a, b) => a.i - b.i).map((it) => it.value), ["q", "h", "w"]);
});

test("layout: a pickup time signature does not stretch the figures", () => {
  // Für Elise style: a 1/8 marker, then 3/8 bars of 0.75 s at 120 bpm after a pickup.
  const song = { tempo_us: 500000, time_signature: [1, 8], key_sig: "C", duration: 3,
    bars: [0, 0.25, 1.0, 1.75, 2.5] };
  const notes = [
    { t: 0.0, d: 0.25, n: 76, h: "R", i: 0 },
    { t: 1.0, d: 0.25, n: 76, h: "R", i: 1 },
    { t: 1.75, d: 0.75, n: 69, h: "R", i: 2 },
  ];
  const v = S.layout(notes, song).items.sort((a, b) => a.i - b.i).map((it) => it.value + it.dots);
  assert.deepEqual(v, ["80", "80", "q1"]);
});

test("noteName tolerates the natural sign", () => {
  assert.equal(S.noteName(65, "n"), "Fa");
  assert.equal(S.noteName(71, "n"), "Si");
});
