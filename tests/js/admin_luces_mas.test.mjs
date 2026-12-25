// Pure-function tests for webinterface/static/touch/admin_luces_mas.js (run with `node --test tests/js/*.test.mjs`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../../webinterface/static/touch/admin_luces_mas.js");

test("noteName gives Spanish note names with the octave (60 is Do4)", () => {
  assert.equal(L.noteName(60), "Do4");
  assert.equal(L.noteName(61), "Do#4");
  assert.equal(L.noteName(69), "La4");
  assert.equal(L.noteName(21), "La0");
  assert.equal(L.noteName(108), "Do8");
  assert.equal(L.noteName(20), "Sol#0");
  assert.equal(L.noteName("x"), "–");
  assert.equal(L.noteName(200), "–");
});

test("colormapCss makes a linear-gradient from sampled colours", () => {
  const lut = [];
  for (let i = 0; i < 64; i++) lut.push([i * 4, 255 - i * 4, 0]);
  const css = L.colormapCss(lut);
  assert.match(css, /^linear-gradient\(90deg, #00FF00 0%, /);
  assert.match(css, /#FC0300 100%\)$/);
  assert.equal((css.match(/#/g) || []).length, 12);
  assert.equal(L.colormapCss([[255, 0, 0], [0, 0, 255]]), "linear-gradient(90deg, #FF0000 0%, #0000FF 100%)");
  assert.equal(L.colormapCss([]), "");
  assert.equal(L.colormapCss(null), "");
  assert.equal(L.colormapCss([[1, 2, 3], ["a", 2, 3]]), "");
});

test("visibleParams shows only the selected colour mode's parameters", () => {
  assert.deepEqual(L.visibleParams("Single"), ["color"]);
  assert.deepEqual(L.visibleParams("Multicolor"), ["multicolor"]);
  assert.ok(L.visibleParams("Rainbow").includes("rainbow_colormap"));
  assert.ok(!L.visibleParams("Rainbow").includes("velocityrainbow_curve"));
  assert.ok(L.visibleParams("VelocityRainbow").includes("velocityrainbow_curve"));
  assert.deepEqual(L.visibleParams("Speed"), ["slowest", "fastest", "speed_max_notes", "speed_period_in_seconds"]);
  assert.deepEqual(L.visibleParams("Gradient"), ["gradStart", "gradEnd"]);
  assert.deepEqual(L.visibleParams("Scale"), ["scale_key", "inScale", "notInScale"]);
  assert.deepEqual(L.visibleParams("Nope"), []);
  for (const m of L.COLOR_MODES) {
    assert.ok(L.MODE_TEXT[m.id], m.id);
    assert.ok(L.visibleParams(m.id).length > 0, m.id);
  }
});

test("lightParams: what each effect-on-press mode asks for", () => {
  assert.deepEqual(L.lightParams("Normal"), []);
  assert.deepEqual(L.lightParams("Fading"), ["fading_speed"]);
  assert.deepEqual(L.lightParams("Velocity"), ["velocity_speed"]);
  assert.deepEqual(L.lightParams("Pedal"), ["pedal_speed"]);
  assert.equal(L.lightParams("Pulse").length, 4);
});

test("time and schedule formatting", () => {
  assert.equal(L.formatTime(0), "00:00");
  assert.equal(L.formatTime(18 * 60 + 5), "18:05");
  assert.equal(L.formatTime(5000), "23:59");
  assert.equal(L.parseTime("18:30"), 18 * 60 + 30);
  assert.equal(L.parseTime("7.05"), 7 * 60 + 5);
  assert.equal(L.parseTime("1830"), 18 * 60 + 30);
  assert.equal(L.parseTime("9"), 9 * 60);
  assert.equal(L.parseTime("24:00"), null);
  assert.equal(L.parseTime("12:61"), null);
  assert.equal(L.parseTime("abc"), null);
  assert.equal(L.daysLabel([0, 1, 2, 3, 4, 5, 6]), "Todos los días");
  assert.equal(L.daysLabel([0, 1, 2, 3, 4]), "De lunes a viernes");
  assert.equal(L.daysLabel([5, 6]), "Fines de semana");
  assert.equal(L.daysLabel([2, 0]), "Lun, Mié");
  assert.equal(L.daysLabel([]), "Ningún día");
  assert.equal(L.scheduleLabel({ startTime: "18:00", endTime: "20:30", days: [5, 6] }), "18:00 – 20:30 · Fines de semana");
  assert.deepEqual(L.toggleDay([1, 3], 2), [1, 2, 3]);
  assert.deepEqual(L.toggleDay([1, 2, 3], 2), [1, 3]);
});

test("readSchedule keeps valid entries and cleans them", () => {
  const out = L.readSchedule([
    { enabled: false, startTime: "8:05", endTime: "09:00", days: [6, "1", 1, 9] },
    { startTime: "x", endTime: "09:00", days: [1] },
    null, "no"
  ]);
  assert.deepEqual(out, [{ enabled: false, startTime: "08:05", endTime: "09:00", days: [1, 6] }]);
  assert.deepEqual(L.readSchedule(undefined), []);
  assert.equal(L.readSchedule([{ startTime: "10:00", endTime: "11:00", days: [0] }])[0].enabled, true);
});

test("scale keys: 12 notes, major or minor", () => {
  assert.deepEqual(L.scaleInfo(0), { note: 0, minor: false });
  assert.deepEqual(L.scaleInfo(14), { note: 2, minor: true });
  assert.equal(L.scaleKeyOf(9, true), 21);
  assert.equal(L.scaleKeyOf(9, false), 9);
  assert.equal(L.scaleName(21), "La menor");
  assert.equal(L.scaleName(1), "Do# mayor");
  assert.equal(L.NOTE_NAMES.length, 12);
});

test("preset names", () => {
  assert.equal(L.presetName("Mi luz.xml"), "Mi luz");
  assert.deepEqual(L.cleanPresets(["a.xml", "b.txt", 5, "C.XML"]), ["a.xml", "C.XML"]);
  assert.equal(L.validPresetName("  Noche de cine "), "Noche de cine");
  assert.equal(L.validPresetName("a.xml"), "a");
  assert.equal(L.validPresetName("../x"), null);
  assert.equal(L.validPresetName("a/b"), null);
  assert.equal(L.validPresetName(""), null);
  assert.equal(L.validPresetName("x".repeat(41)), null);
});

test("fields convert to and from what the server stores", () => {
  assert.equal(L.fieldValue("fading_speed", "1500"), 1.5);
  assert.equal(L.fieldOut("fading_speed", 1.5), 1500);
  assert.equal(L.fieldValue("pulse_flicker_speed", "30"), 4.8);       // rad/s → Hz
  assert.equal(L.fieldOut("pulse_flicker_speed", 4.8), 30.1593);      // Hz → rad/s
  assert.equal(L.fieldValue("rainbow_scale", "5000"), 1024);          // clamped
  assert.equal(L.fieldValue("rainbow_scale", undefined), 100);        // default
  assert.equal(L.fieldValue("speed_max_notes", "0"), 1);              // never 0 (division)
  assert.equal(L.fieldValue("pulse_flicker_strength", "0"), 1);       // the server turns 0 into 5
});

test("readSettings validates and reads every part", () => {
  const s = L.readSettings({
    color_mode: "Multicolor", light_mode: "Pulse", multicolor: "[[255, 0, 0], [0, 0, 255]]",
    multicolor_range: [[20, 54], [54, 108]], multicolor_iteration: "1", scale_key: "14",
    led_color: "ff8000", rainbow_colormap: "Pastel", fadingspeed: "2000", velocity_speed: "3000",
    pedal_speed: "4000"
  }, { led_animation: "Aurora", led_animation_speed: "250", led_animation_delay: "5",
        idle_timeout_minutes: "10",
       idle_animation_schedule: [{ startTime: "20:00", endTime: "22:00", days: [0] }] });
  assert.equal(s.colorMode, "Multicolor");
  assert.equal(s.lightMode, "Pulse");
  assert.deepEqual(s.multicolor, [
    { index: 0, hex: "FF0000", left: 20, right: 54 }, { index: 1, hex: "0000FF", left: 54, right: 108 }]);
  assert.equal(s.iteration, true);
  assert.equal(s.scaleKey, 14);
  assert.equal(s.color, "FF8000");
  assert.equal(s.rainbow_colormap, "Pastel");
  assert.equal(s.velocityrainbow_colormap, "Rainbow-FastLED");
  assert.equal(s.fading_speed, 2);
  assert.equal(s.velocity_speed, 3);
  assert.equal(s.pedal_speed, 4);
  assert.equal(s.idleType, "Aurora");
  assert.equal(s.animSpeed, "custom");
  assert.equal(s.animSpeedMs, 250);
  assert.equal(s.animation_delay, 5);
  assert.equal(s.schedule.length, 1);
  assert.equal(L.speedLabel(s), "Personalizada (250 ms)");
});

test("readSettings falls back to safe defaults", () => {
  const s = L.readSettings({ color_mode: "Hacked", light_mode: 5, multicolor: "garbage", led_color: "zz" }, {});
  assert.equal(s.colorMode, "Single");
  assert.equal(s.lightMode, "Normal");
  assert.deepEqual(s.multicolor, []);
  assert.equal(s.color, "FFFFFF");
  assert.equal(s.animSpeed, "Medium");
  assert.equal(L.speedLabel(s), "Media");
  assert.deepEqual(s.schedule, []);
});

test("every palette entry is a valid colour", () => {
  assert.ok(L.PALETTE.length >= 12);
  for (const c of L.PALETTE) assert.equal(L.hexOf(c.hex), c.hex);
  assert.equal(L.inkFor("FFFFFF"), "#14182e");
  assert.equal(L.inkFor("0000FF"), "#ffffff");
});

test("background light and side lights are read here", () => {
  const s = L.readSettings({ backlight_brightness: "40", backlight_color: "#FFaa00", disable_backlight_on_idle: "1",
    sides_color_mode: "RGB", sides_color: "#00ff00" }, {});
  assert.deepEqual([s.backlight_brightness, s.backlightColor, s.idleOff, s.sidesMode, s.sidesColor],
    [40, "FFAA00", true, "RGB", "00FF00"]);
  assert.equal(L.readSettings({}, {}).sidesMode, "Off");
});
