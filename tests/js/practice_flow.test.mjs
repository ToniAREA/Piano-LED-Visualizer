// Flow tests for practicePage (webinterface/static/touch/practice.js) with a fake
// window.Touch: which engine settings it sends, and in which order.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const P = require("../../webinterface/static/touch/practice.js");

const CONFIG = { song: "a.mid", notesUrl: "/touch/api/song_notes", stateUrl: "/touch/api/practice/state",
  noteNames: true };
const settle = () => new Promise((r) => setTimeout(r, 0));
async function until(cond, ms = 2000) {
  const end = Date.now() + ms;
  while (!cond()) {
    if (Date.now() > end) throw new Error("timeout");
    await new Promise((r) => setTimeout(r, 5));
  }
}

/** A fake Touch: every api() call is recorded; replies come from `routes` (or are held). */
function fakeTouch(routes) {
  const calls = [];
  const T = {
    calls,
    toasts: [],
    api(path) {
      calls.push(path);
      for (const [prefix, reply] of routes) {
        if (path.startsWith(prefix)) return typeof reply === "function" ? reply(path) : Promise.resolve(reply);
      }
      return Promise.resolve({ ok: true, status: 200, data: { success: true } });
    },
    toast(msg) { T.toasts.push(msg); },
    errorText(code) { return "error:" + code; },
    toggleNoteNames() {},
  };
  return T;
}

function install(T) {
  globalThis.window = { Touch: T, addEventListener() {} };
  globalThis.requestAnimationFrame = () => 0;  // the live view is not built here
}

const IDLE = { ok: true, status: 200, data: { success: true, busy: false, running: false, loading: 4, song: "a.mid" } };
const settingName = (path) => (/setting_name=([a-z_]+)/.exec(path) || [])[1];

test("summary -> «Otra vez» sends stop_learning_song, then start_learning_song", async () => {
  const T = fakeTouch([["/touch/api/practice/state", IDLE]]);
  install(T);
  const page = P.practicePage(CONFIG);
  page.phase = "summary";   // the song ended by itself
  page.again();
  await until(() => T.calls.some((c) => settingName(c) === "start_learning_song"));
  const sent = T.calls.map(settingName).filter(Boolean);
  const start = sent.indexOf("start_learning_song");
  assert.ok(start > 0, sent.join(","));
  assert.equal(sent[start - 1], "stop_learning_song", sent.join(","));
  await settle();
  assert.equal(page.phase, "playing");
});

test("EMPEZAR never sends start_learning_song while the engine is busy", async () => {
  const busy = { ok: true, status: 200, data: { success: true, busy: true, running: false } };
  const T = fakeTouch([["/touch/api/practice/state", busy]]);
  install(T);
  const page = P.practicePage(CONFIG);
  page.phase = "setup";
  page.start();
  await settle(); await settle();
  assert.ok(!T.calls.some((c) => settingName(c) === "start_learning_song"));
  assert.equal(page.phase, "setup");
  page.stopping = false;
});

test("the setup waits for song_notes before EMPEZAR can be tapped", async () => {
  let releaseNotes;
  const notes = new Promise((r) => { releaseNotes = r; });
  const T = fakeTouch([
    ["/touch/api/song_notes", () => notes],
    ["/touch/api/practice/state", IDLE],
    ["/api/get_learning_status", { ok: true, status: 200, data: { hands: 0, practice: 0, set_tempo: 100 } }],
  ]);
  install(T);
  const page = P.practicePage(CONFIG);
  page.load();
  await until(() => T.calls.includes("/api/get_learning_status"));
  await settle(); await settle();
  assert.equal(page.phase, "loading");   // status known, notes still on their way
  releaseNotes({ ok: true, status: 200, data: { notes: [], bars: [], duration: 155 } });
  await until(() => page.phase === "setup");
  assert.equal(page.lengthText, "2:35");
  assert.ok(page.songData());
});

test("a failed song_notes still reaches the setup (no staff)", async () => {
  const T = fakeTouch([
    ["/touch/api/song_notes", { ok: false, status: 400, data: { error: "invalid_song" } }],
    ["/touch/api/practice/state", IDLE],
    ["/api/get_learning_status", { ok: true, status: 200, data: {} }],
  ]);
  install(T);
  const page = P.practicePage(CONFIG);
  page.load();
  await until(() => page.phase === "setup");
  assert.equal(page.songData(), null);
});

test("countText uses the singular for one", () => {
  assert.equal(P.countText(1, "nota", "notas"), "1 nota");
  assert.equal(P.countText(0, "fallo", "fallos"), "0 fallos");
  assert.equal(P.countText(12, "nota", "notas"), "12 notas");
});
