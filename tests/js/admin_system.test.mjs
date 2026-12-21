// Pure-function tests for webinterface/static/touch/admin_system.js (run with `node --test tests/js/*.test.mjs`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const S = require("../../webinterface/static/touch/admin_system.js");

test("formatBytes uses a Spanish decimal comma and the right unit", () => {
  assert.equal(S.formatBytes(0), "0 B");
  assert.equal(S.formatBytes(1023), "1023 B");
  assert.equal(S.formatBytes(1536), "1,5 KB");
  assert.equal(S.formatBytes(10 * 1024 * 1024), "10 MB");
  assert.equal(S.formatBytes(3.7 * 1024 ** 3), "3,7 GB");
  assert.equal(S.formatBytes(2 * 1024 ** 4), "2,0 TB");
  assert.equal(S.formatBytes(-1), "—");
  assert.equal(S.formatBytes("x"), "—");
  assert.equal(S.formatBytes(null), "0 B");
});

test("percent clamps and rounds", () => {
  assert.equal(S.percent(37.6), 38);
  assert.equal(S.percent(-5), 0);
  assert.equal(S.percent(250), 100);
  assert.equal(S.percent("abc"), 0);
  assert.equal(S.percent(undefined), 0);
});

test("readStats builds the cards and rejects an unusable answer", () => {
  assert.equal(S.readStats(null), null);
  assert.equal(S.readStats({}), null);
  const cards = S.readStats({
    cpu_usage: 12.4, cpu_count: 4, cpu_freq: 1500.2, cpu_temp: 48.6, memory_usage_percent: 41.2,
    memory_usage_total: 4 * 1024 ** 3, memory_usage_used: 1.5 * 1024 ** 3, card_space_percent: 20,
    card_space_used: 6 * 1024 ** 3, card_space_total: 30 * 1024 ** 3, upload: 2048, download: 5 * 1024 ** 2,
    cpu_pid: 3.2, memory_pid: 80 * 1024 ** 2
  });
  assert.deepEqual(cards.map((c) => c.key), ["cpu", "ram", "disk", "net", "proc"]);
  assert.equal(cards[0].big, "12 %");
  assert.equal(cards[0].sub, "49 °C · 1500 MHz · 4 núcleos");
  assert.equal(cards[1].sub, "1,5 GB de 4,0 GB");
  assert.equal(cards[2].pct, 20);
  assert.equal(cards[3].pct, -1);
  assert.equal(cards[3].big, "↓ 5,0 MB");
  assert.equal(cards[4].sub, "80 MB de memoria");
});

test("readStats without temperature or frequency still reads", () => {
  const cards = S.readStats({ cpu_usage: 5, cpu_count: 1, cpu_temp: 0 });
  assert.equal(cards[0].sub, "1 núcleo");
});

test("filterTimezones matches words, ignoring case, accents and underscores", () => {
  const zones = ["Europe/Madrid", "America/New_York", "America/Argentina/Buenos_Aires", "Atlantic/Canary", "UTC"];
  assert.deepEqual(S.filterTimezones(zones, "", 10).items, zones);
  assert.deepEqual(S.filterTimezones(zones, "madrid").items, ["Europe/Madrid"]);
  assert.deepEqual(S.filterTimezones(zones, "NEW york").items, ["America/New_York"]);
  assert.deepEqual(S.filterTimezones(zones, "america").items.length, 2);
  assert.deepEqual(S.filterTimezones(zones, "argentina buenos").items, ["America/Argentina/Buenos_Aires"]);
  assert.equal(S.filterTimezones(zones, "zzz").total, 0);
  const some = S.filterTimezones(zones, "", 2);
  assert.equal(some.items.length, 2);
  assert.equal(some.total, 5);
  assert.deepEqual(S.filterTimezones(null, "x"), { items: [], total: 0 });
  assert.deepEqual(S.filterTimezones(["ok", 5, ""], "").items, ["ok"]);
});

test("tzLabel reads better and cleanLog trims", () => {
  assert.equal(S.tzLabel("America/New_York"), "America / New York");
  assert.equal(S.cleanLog("\r\n\r\nuno\r\ndos\r\n\n"), "uno\ndos");
  assert.equal(S.cleanLog(5), "");
});

test("screenIsOn accepts bool, number and string; LCD labels", () => {
  for (const v of [true, 1, "1", "true"]) assert.equal(S.screenIsOn(v), true);
  for (const v of [false, 0, "0", null, undefined]) assert.equal(S.screenIsOn(v), false);
  assert.equal(S.lcdLabel("1in3"), "1,3 pulgadas");
  assert.equal(S.lcdLabel("x"), "");
  assert.deepEqual(S.LOG_CHOICES, [50, 100, 300]);
});
