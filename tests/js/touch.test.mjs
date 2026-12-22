// Tests for webinterface/static/touch/touch.js helpers (run with `node --test tests/js/`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const events = [];
// Minimal browser globals: the PIN pad answers every pin-request with success.
globalThis.window = {
  dispatchEvent(e) {
    events.push(e.type);
    if (e.type === "pin-request") e.detail.resolve(true);
  },
};
if (typeof globalThis.CustomEvent !== "function") {
  globalThis.CustomEvent = class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } };
}
const T = require("../../webinterface/static/touch/touch.js");

const reply = (status, data) => ({ ok: status < 400, status, json: () => Promise.resolve(data) });

test("adminUpload: a 403 asks for the PIN and re-sends with a new FormData", async () => {
  const calls = [];
  const replies = [reply(403, { error: "admin_required" }), reply(200, { success: true, song: "a.mid" })];
  globalThis.fetch = (path, opts) => { calls.push({ path, opts }); return Promise.resolve(replies.shift()); };
  events.length = 0;
  const file = new File([new Uint8Array([77, 84, 104, 100])], "a.mid");
  const res = await T.adminUpload("/touch/api/admin/songs/upload", file);
  assert.equal(res.ok, true);
  assert.equal(res.data.song, "a.mid");
  assert.deepEqual(events, ["pin-request"]);
  assert.equal(calls.length, 2);
  for (const c of calls) {
    assert.equal(c.path, "/touch/api/admin/songs/upload");
    assert.equal(c.opts.method, "POST");
    assert.ok(c.opts.body instanceof FormData);
    assert.equal(c.opts.body.get("file").name, "a.mid");
  }
  assert.notEqual(calls[0].opts.body, calls[1].opts.body);
});

test("adminUpload: a cancelled PIN does not re-send", async () => {
  const calls = [];
  globalThis.fetch = (path, opts) => { calls.push(opts); return Promise.resolve(reply(403, { error: "admin_required" })); };
  const saved = globalThis.window.dispatchEvent;
  globalThis.window.dispatchEvent = (e) => { if (e.type === "pin-request") e.detail.resolve(false); };
  try {
    const res = await T.adminUpload("/x", new File(["x"], "a.mid"));
    assert.equal(res.data.error, "cancelled");
    assert.equal(calls.length, 1);
  } finally {
    globalThis.window.dispatchEvent = saved;
  }
});

test("keyboard: max defaults to 20, symbols off; options override both", () => {
  const k = T.onScreenKeyboard();
  k.start({ resolve() {} });
  assert.equal(T.MAX_NAME, 20);
  assert.equal(k.max, 20);
  assert.equal(k.symbols, false);
  k.toggleLayer();
  assert.equal(k.layer, "abc");
  k.start({ resolve() {}, max: 120, symbols: true });
  assert.equal(k.max, 120);
  k.toggleLayer();
  assert.equal(k.layer, "123");
  k.start({ resolve() {} });
  assert.equal(k.layer, "abc");
  assert.equal(k.max, 20);
});

test("keyboard: digits and punctuation only with symbols; letters, ñ and ü always", () => {
  for (const ch of ["a", "Z", "ñ", "ü", "Ü", "é"]) assert.equal(T.keyAllowed(ch, false), true, ch);
  for (const ch of ["3", "(", ")", "-", "'", "?", "/", "&", "+", ".", ",", ":", "!"]) {
    assert.equal(T.keyAllowed(ch, false), false, ch);
    assert.equal(T.keyAllowed(ch, true), true, ch);
  }
  for (const ch of ["<", ">", "Enter", ""]) assert.equal(T.keyAllowed(ch, true), false, ch);
});

test("keyboard: typing digits, brackets and ü on the symbols layer", () => {
  const k = T.onScreenKeyboard();
  k.start({ resolve() {}, symbols: true, max: 120, value: "F" });
  k.type("ü"); k.type("r"); k.space(); k.type("E");
  for (const ch of ["(", "3", ")"]) k.type(ch);
  assert.equal(k.value, "Für E(3)");
});

test("updateHint: one plain line per check state", () => {
  assert.equal(T.updateHint(false, {}, false), "No disponible en este equipo.");
  assert.equal(T.updateHint(true, {}, true), "Buscando una versión nueva…");
  assert.match(T.updateHint(true, { state: "available", commits: 1 }, false), /^Hay 1 cambio nuevo\./);
  assert.match(T.updateHint(true, { state: "available", commits: 3 }, false), /^Hay 3 cambios nuevos\./);
  assert.equal(T.updateHint(true, { state: "up_to_date", version: "abc1234" }, false),
    "Está al día (versión abc1234).");
  assert.match(T.updateHint(true, { state: "error" }, false), /Internet/);
  assert.match(T.updateHint(true, { state: "no_git" }, false), /deploy\.sh/);
  assert.match(T.updateHint(true, { state: "unknown" }, false), /GitHub/);
});

test("updateWaitText follows the install steps", () => {
  assert.match(T.updateWaitText("updating"), /Descargando/);
  assert.match(T.updateWaitText("installing"), /Instalando/);
  assert.match(T.updateWaitText("finished"), /Reiniciando/);
  assert.match(T.updateWaitText("checking"), /Preparando/);
});

test("adminSystem: a tap installs only when a new version is known", () => {
  const sys = T.adminSystem();
  const called = [];
  sys.checkUpdate = () => called.push("check");
  sys.installUpdate = () => called.push("install");
  sys.update = { supported: true, check: { state: "up_to_date" } };
  sys.updateTap();
  sys.update = { supported: true, check: { state: "available", commits: 2 } };
  sys.updateTap();
  sys.waiting = "update";
  sys.updateTap();  // ignored while the full-screen message is up
  assert.deepEqual(called, ["check", "install"]);
});

test("keyboard: every Wi-Fi password character can be typed on the symbols layer", () => {
  const wanted = "_@#$%&*+=!?/\\\"':;,.-()[]0123456789ñ";
  const onLayer = new Set(T.SYMBOL_ROWS.flat());
  const k = T.onScreenKeyboard();
  k.start({ resolve() {}, symbols: true, max: 120, value: "x" });
  for (const ch of wanted) {
    assert.ok(onLayer.has(ch), "missing key " + ch);
    assert.equal(T.keyAllowed(ch, true), true, "physical " + ch);
    const before = k.value;
    k.type(ch);
    assert.equal(k.value.slice(before.length).toLowerCase(), ch, ch);
  }
});

test("keyboard: symbol rows are unique, at most 10 keys (48 px+ each in 776 px) and 4 rows", () => {
  assert.equal(T.SYMBOL_ROWS.length, 4);
  const all = T.SYMBOL_ROWS.flat();
  assert.equal(new Set(all).size, all.length);
  for (const row of T.SYMBOL_ROWS) assert.ok(row.length <= 10);
  assert.ok((776 - 9 * 6) / 10 >= 48);
});

test("keyboard: plain mode never capitalises (passwords, host names)", () => {
  const k = T.onScreenKeyboard();
  k.start({ resolve() {} });
  k.type("a");
  assert.equal(k.value, "A");  // names start with a capital
  k.start({ resolve() {}, plain: true });
  k.type("a"); k.type(" "); k.type("b");
  assert.equal(k.value, "a b");
});

function fakeKeys() {
  const on = {};
  T.keyLights({ addEventListener: (type, fn) => { on[type] = fn; } });
  const key = (disabled = false) => {
    const classes = new Set();
    const el = { disabled, lit: () => classes.has("is-lit"),
      classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c) } };
    el.closest = () => el;
    return el;
  };
  return { on, key };
}

test("keys: a quick tap stays lit for a minimum time, then goes off", (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"] });
  const { on, key } = fakeKeys();
  const k = key();
  on.pointerdown({ target: k, pointerId: 1 });
  on.pointerup({ pointerId: 1 });
  t.mock.timers.tick(T.KEY_LIT_MS - 1);
  assert.equal(k.lit(), true);
  t.mock.timers.tick(1);
  assert.equal(k.lit(), false);
});

test("keys: a held key stays lit; a repeated tap is not cut short by the first one", (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"] });
  const { on, key } = fakeKeys();
  const k = key();
  on.pointerdown({ target: k, pointerId: 1 });
  t.mock.timers.tick(5000);
  assert.equal(k.lit(), true);
  on.pointerup({ pointerId: 1 });
  on.pointerdown({ target: k, pointerId: 2 });
  t.mock.timers.tick(100);
  assert.equal(k.lit(), true);
  on.pointercancel({ pointerId: 2 });
  t.mock.timers.tick(T.KEY_LIT_MS);
  assert.equal(k.lit(), false);
});

test("keys: disabled keys and other elements do not light up", () => {
  const { on, key } = fakeKeys();
  const k = key(true);
  on.pointerdown({ target: k, pointerId: 1 });
  assert.equal(k.lit(), false);
  on.pointerdown({ target: { closest: () => null }, pointerId: 1 });
});

test("swipeAxis: brightness needs a clearly vertical movement", () => {
  assert.equal(T.swipeAxis(3, 5), null);
  assert.equal(T.swipeAxis(9, 4), "x");
  assert.equal(T.swipeAxis(5, -20), "y");
  assert.equal(T.swipeAxis(15, 16), null);
});
