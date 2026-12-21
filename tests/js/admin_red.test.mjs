// Pure-function tests for webinterface/static/touch/admin_red.js (run with `node --test tests/js/*.test.mjs`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const R = require("../../webinterface/static/touch/admin_red.js");

test("signalBars maps percent to 0..4 bars", () => {
  assert.equal(R.signalBars(100), 4);
  assert.equal(R.signalBars(80), 4);
  assert.equal(R.signalBars(79), 3);
  assert.equal(R.signalBars(60), 3);
  assert.equal(R.signalBars(40), 2);
  assert.equal(R.signalBars(10), 1);
  assert.equal(R.signalBars(0), 1);
  assert.equal(R.signalBars(null), 0);
  assert.equal(R.signalBars("x"), 0);
  assert.equal(R.signalBars(-Infinity), 0);
});

test("cleanNetworks drops hidden names, keeps the strongest per name and sorts", () => {
  const list = R.cleanNetworks([
    { ESSID: "Casa", "Signal Strength": 40 },
    { ESSID: "", "Signal Strength": 90 },
    { ESSID: "Vecino <b>\"x\"", "Signal Strength": 95.4 },
    { ESSID: "Casa", "Signal Strength": 70 },
    { "Signal Strength": 50 },
    null,
    { ESSID: "Débil", "Signal Strength": -Infinity }
  ]);
  assert.deepEqual(list.map((n) => n.name), ["Vecino <b>\"x\"", "Casa", "Débil"]);
  assert.equal(list[0].pct, 95);
  assert.equal(list[1].pct, 70);
  assert.equal(list[1].bars, 3);
  assert.equal(list[2].pct, 0);
  assert.deepEqual(R.cleanNetworks(undefined), []);
  assert.deepEqual(R.cleanNetworks("no"), []);
});

test("readConnection tells wifi, hotspot, cable and nothing apart", () => {
  assert.deepEqual(R.readConnection({ connected_wifi: "Casa", connected_wifi_address: "AA:BB" }), { state: "wifi", name: "Casa" });
  assert.deepEqual(R.readConnection({ connected_wifi: "Running as hotspot", connected_wifi_address: "" }), { state: "hotspot", name: "PianoLEDVisualizer" });
  assert.equal(R.readConnection({ connected_wifi: "Connected", connected_wifi_address: "" }).state, "wired");
  assert.equal(R.readConnection({ connected_wifi: "Not connected to any Wi-Fi network.", connected_wifi_address: "" }).state, "none");
  assert.equal(R.readConnection(undefined).state, "none");
  assert.equal(R.readConnection({ connected_wifi: null }).state, "none");
});

test("hostName strips .local only as a suffix", () => {
  assert.equal(R.hostName("pianoled.local"), "pianoled");
  assert.equal(R.hostName("piano"), "piano");
  assert.equal(R.hostName("casa.LOCAL"), "casa");
  assert.equal(R.hostName(null), "");
});

test("validateHostName follows the backend rule (letters, digits, hyphens)", () => {
  assert.equal(R.validateHostName("pianoled"), null);
  assert.equal(R.validateHostName("piano-2"), null);
  assert.ok(R.validateHostName(""));
  assert.ok(R.validateHostName("piano led"));
  assert.ok(R.validateHostName("piano.local"));
  assert.ok(R.validateHostName("pianó"));
  assert.ok(R.validateHostName("-piano"));
  assert.ok(R.validateHostName("piano-"));
  assert.ok(R.validateHostName("a".repeat(64)));
  assert.equal(R.validateHostName("a".repeat(63)), null);
});

test("password rules: Wi-Fi may be empty, both need 8 to 63", () => {
  assert.equal(R.validateWifiPassword(""), null);
  assert.ok(R.validateWifiPassword("1234567"));
  assert.equal(R.validateWifiPassword("12345678"), null);
  assert.ok(R.validateWifiPassword("x".repeat(64)));
  assert.ok(R.validateHotspotPassword(""));
  assert.ok(R.validateHotspotPassword("1234567"));
  assert.equal(R.validateHotspotPassword("12345678"), null);
  assert.equal(R.validateHotspotPassword("x".repeat(63)), null);
});

test("shortName truncates long names", () => {
  assert.equal(R.shortName("Casa"), "Casa");
  assert.equal(R.shortName("a".repeat(30), 10), "aaaaaaaaa…");
});
