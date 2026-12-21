// Pure-function tests for webinterface/static/touch/admin_tira.js (run with `node --test tests/js/*.test.mjs`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const T = require("../../webinterface/static/touch/admin_tira.js");

test("stepValue clamps and avoids float noise", () => {
  assert.equal(T.stepValue(1, 0.1, 0.1, 10, 1), 1.1);
  assert.equal(T.stepValue(0.2, 0.1, 0.1, 10, 1), 0.3);
  assert.equal(T.stepValue(0.1, -0.1, 0.1, 10, 1), 0.1);
  assert.equal(T.stepValue(250, 10, -255, 255, 0), 255);
  assert.equal(T.stepValue(-250, -10, -255, 255, 0), -255);
});

test("formatNumber uses a decimal comma", () => {
  assert.equal(T.formatNumber(2.8, 1), "2,8");
  assert.equal(T.formatNumber(1, 1), "1,0");
  assert.equal(T.formatNumber(176, 0), "176");
  assert.equal(T.formatNumber("x", 0), "–");
});

test("parseNumberInput accepts comma or dot and clamps", () => {
  assert.equal(T.parseNumberInput("2,8", 0.1, 10, 1), 2.8);
  assert.equal(T.parseNumberInput(" 2.84 ", 0.1, 10, 1), 2.8);
  assert.equal(T.parseNumberInput("-12", -255, 255, 0), -12);
  assert.equal(T.parseNumberInput("5000", 1, 1000, 0), 1000);
  assert.equal(T.parseNumberInput("0", 1, 1000, 0), 1);
  assert.equal(T.parseNumberInput("abc", 1, 1000, 0), null);
  assert.equal(T.parseNumberInput("", 1, 1000, 0), null);
  assert.equal(T.parseNumberInput("1-2", 1, 1000, 0), null);
});

test("parseOffsets reads text or lists and drops garbage", () => {
  assert.deepEqual(T.parseOffsets("[[100, 1], [60, -2]]"), [[100, 1], [60, -2]]);
  assert.deepEqual(T.parseOffsets([[70, 3]]), [[70, 3]]);
  assert.deepEqual(T.parseOffsets([[70], "x", [null, 1], ["72", "-1"]]), [[72, -1]]);
  assert.deepEqual(T.parseOffsets("no json"), []);
  assert.deepEqual(T.parseOffsets(undefined), []);
});

test("offset keys: key number is the MIDI note minus 20, and the server pair is note,move", () => {
  assert.equal(T.keyOfNote(60), 40);
  assert.equal(T.noteOfKey(40), 60);
  assert.equal(T.offsetPair(40, -2), "60,-2");
});

test("readSettings validates what /api/get_settings returns", () => {
  const s = T.readSettings({
    led_count: "176", leds_per_meter: "144", led_shift: "-3", led_reverse: "1", led_gamma: "2.8",
    backlight_brightness: "40", backlight_color: "#FFaa00", disable_backlight_on_idle: "1",
    sides_color_mode: "RGB", sides_color: "#00ff00", skipped_notes: "Finger-based", led_pin: "19",
    note_offsets: "[[100, 1]]"
  });
  assert.equal(s.led_count, 176); assert.equal(s.shift, -3); assert.equal(s.reverse, 1);
  assert.equal(s.gamma, 2.8); assert.equal(s.backlight, 40); assert.equal(s.backlightColor, "FFAA00");
  assert.equal(s.idleOff, true); assert.equal(s.sidesMode, "RGB"); assert.equal(s.sidesColor, "00FF00");
  assert.equal(s.skipped, "Finger-based"); assert.equal(s.pin, "19"); assert.deepEqual(s.offsets, [[100, 1]]);
  const d = T.readSettings({ led_count: "99999", skipped_notes: "?", led_pin: "7", backlight_color: "red" });
  assert.equal(d.led_count, 1000); assert.equal(d.skipped, "None"); assert.equal(d.pin, "");
  assert.equal(d.backlightColor ?? "", ""); assert.equal(d.sidesMode, "Off"); assert.equal(d.reverse, 0);
});

test("calibStep follows the phases of /api/led_calibration", () => {
  assert.equal(T.calibStep({ phase: "lowest" }).kind, "lowest");
  assert.match(T.calibStep({ phase: "lowest" }).title, /izquierda/);
  assert.match(T.calibStep({ phase: "highest" }).title, /derecha/);
  const sweep = T.calibStep({ phase: "sweep", led: 12, step: 3, steps: 20, can_undo: true });
  assert.equal(sweep.kind, "sweep"); assert.equal(sweep.canSkip, true); assert.equal(sweep.canUndo, true);
  assert.equal(sweep.progress, "Luz 12 · paso 3 de 20");
  const done = T.calibStep({ phase: "done", result: { reverse: 0, shift: 1, note_offsets: [] } });
  assert.equal(done.kind, "done"); assert.equal(done.canSave, true); assert.equal(done.canSkip, false);
  const failed = T.calibStep({ phase: "done", result: null });
  assert.equal(failed.kind, "failed"); assert.equal(failed.canSave, false);
  assert.equal(T.calibStep(null).kind, "lowest");
});

test("resultLines and powerText", () => {
  const lines = T.resultLines({ reverse: 1, shift: -4, note_offsets: [[1, 1], [2, 2]], suggested_leds_per_meter: 100 });
  assert.equal(lines[0], "Sentido: invertido"); assert.equal(lines[1], "Desplazamiento: -4");
  assert.equal(lines[2], "Ajustes por tecla: 2"); assert.match(lines[3], /unas 100/);
  assert.deepEqual(T.resultLines(null), []);
  assert.equal(T.powerText({ led_current_a: 0.35, led_power_w: 1.75, led_current_max_a: 10.5 }),
    "0,35 A · 1,8 W (máximo posible 10,5 A)");
  assert.equal(T.powerText({}), "No disponible");
});

test("readPowerSettings: backend values, defaults and limits for the power-estimate steppers", () => {
  assert.deepEqual(T.readPowerSettings({ led_ma_per_channel: 20, led_idle_ma: 1, led_supply_voltage: 5 }),
    { ma_per_channel: 20, idle_ma: 1, supply_voltage: 5 });
  assert.deepEqual(T.readPowerSettings({ led_ma_per_channel: "15.4", led_idle_ma: "0.5", led_supply_voltage: "12" }),
    { ma_per_channel: 15, idle_ma: 0.5, supply_voltage: 12 });
  assert.deepEqual(T.readPowerSettings({}), { ma_per_channel: 20, idle_ma: 1, supply_voltage: 5 });
  assert.deepEqual(T.readPowerSettings({ led_ma_per_channel: 999, led_idle_ma: -3, led_supply_voltage: "x" }),
    { ma_per_channel: 60, idle_ma: 0, supply_voltage: 5 });
  assert.equal(T.FIELDS.idle_ma.setting, "led_idle_ma");
  assert.equal(T.stepValue(1, 0.5, T.FIELDS.idle_ma.min, T.FIELDS.idle_ma.max, T.FIELDS.idle_ma.dec), 1.5);
});
