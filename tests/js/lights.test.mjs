// Pure-function tests for webinterface/static/touch/lights.js (run with `node --test tests/js/`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../../webinterface/static/touch/lights.js");
const HEXES = ["00FF00", "0000FF", "FF8000", "FFFF00", "00FFFF", "FF00FF", "FF0000", "FFFFFF"];

test("serial sender: the last pushed value wins, one request at a time", async () => {
  const sent = [];
  const gates = [];
  const s = L.serialSender((v) => { sent.push(v); return new Promise((r) => gates.push(r)); });
  s.push(60); s.push(70); s.push(80);
  assert.deepEqual(sent, [60]);
  gates[0](true);
  await new Promise((r) => setImmediate(r));
  assert.deepEqual(sent, [60, 80]);
  gates[1](true);
  await new Promise((r) => setImmediate(r));
  assert.deepEqual(sent, [60, 80]);
});

test("serial sender: a failure drops the queue and calls onFail", async () => {
  const sent = [];
  let failed = 0;
  const s = L.serialSender((v) => { sent.push(v); return Promise.resolve(false); }, () => { failed++; });
  s.push(20); s.push(30);
  await new Promise((r) => setImmediate(r));
  assert.deepEqual(sent, [20]);
  assert.equal(failed, 1);
});

test("stepping rounds to tens and stays within 10..100", () => {
  assert.equal(L.stepBrightness(55, 10), 60);
  assert.equal(L.stepBrightness(55, -10), 50);
  assert.equal(L.stepBrightness(50, 10), 60);
  assert.equal(L.stepBrightness(10, -10), 10);
  assert.equal(L.stepBrightness(95, 10), 100);
});

test("preselect maps get_settings; exact brightness, colour, mode, backlight", () => {
  const p = L.preselect({ brightness: "55", color_mode: "Single", led_color: "#ff8000", light_mode: "Fading",
    backlight_brightness: "20" }, HEXES);
  assert.deepEqual(p, { brightness: 55, color: "FF8000", lightMode: "Fading", backlight: 20 });
  assert.equal(L.preselect({ color_mode: "Rainbow" }, HEXES).color, "rainbow");
  assert.equal(L.preselect({ color_mode: "Single", led_color: "#123456" }, HEXES).color, null);
  assert.deepEqual(L.preselect({}, HEXES), { brightness: 50, color: null, lightMode: null, backlight: 0 });
  assert.equal(L.preselect({ brightness: 0 }, HEXES).brightness, 10);
  assert.equal(L.preselect({ light_mode: "Velocity" }, HEXES).lightMode, null);
});
