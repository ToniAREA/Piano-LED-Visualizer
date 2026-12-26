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

/** practicePage playing, with a live view that only records what it is told. */
function playing(T) {
  install(T);
  const page = P.practicePage(CONFIG);
  const log = [];
  let pos = 5;
  const live = { grab: () => log.push("grab"), moveBy: (px) => { log.push("by" + px); pos -= px / 100; },
    moveTo: (t) => { log.push("to" + t); pos = t; }, drop: () => { log.push("drop"); return pos; },
    seekSent: (n) => log.push("sent" + n), position: () => pos, songSeconds: () => 100,
    setSection: (a, b) => log.push("section" + a + "-" + b), halt() {} };
  page.useLive(live);
  page.phase = "playing";
  const ev = (x, y = 0) => ({ pointerId: 1, clientX: x, clientY: y,
    currentTarget: { getBoundingClientRect: () => ({ left: 0, width: 200 }) } });
  return { page, log, ev };
}

test("a finger on the score holds the music and goes on from where it is dropped", async () => {
  const bodies = [];
  const T = fakeTouch([]);
  T.api = (path, body) => { bodies.push([path.split("/").pop(), body]);
    return Promise.resolve({ ok: true, data: { seek: bodies.length } }); };
  const { page, log, ev } = playing(T);
  page.drag("down", ev(300)); page.drag("up", ev(300));        // a tap does nothing
  await settle();
  assert.deepEqual(bodies, []);
  page.drag("down", ev(300)); page.drag("move", ev(303)); page.drag("move", ev(200)); page.drag("up", ev(200));
  await settle(); await settle();
  assert.deepEqual(bodies, [["seek", { hold: true }], ["seek", { pos: 6 }]]);
  assert.deepEqual(log, ["grab", "by-100", "drop", "sent2"]);
});

test("a touch on the song bar goes there", async () => {
  const bodies = [];
  const T = fakeTouch([]);
  T.api = (path, body) => { bodies.push(body); return Promise.resolve({ ok: true, data: { seek: 2 } }); };
  const { page, ev } = playing(T);
  page.drag("down", ev(50), true); page.drag("up", ev(50), true);
  await settle();
  assert.deepEqual(bodies, [{ hold: true }, { pos: 25 }]);
});

test("the end flag shows the section and turns the loop on", async () => {
  const T = fakeTouch([]);
  T.api = () => Promise.resolve({ ok: true, data: { start_point: 10, end_point: 40, start_idx: 4, end_idx: 9, loop: true } });
  const { page, log } = playing(T);
  page.flag("end");
  await settle(); await settle();
  assert.deepEqual([page.startPoint, page.endPoint, page.loop], [10, 40, true]);
  assert.deepEqual(log, ["section4-9"]);
  assert.equal(T.toasts.length, 1);
});

test("a finger that goes up or down does not move the song (it is the brightness)", async () => {
  const T = fakeTouch([]);
  const { page, log, ev } = playing(T);
  page.drag("down", ev(300, 200)); page.drag("move", ev(303, 180)); page.drag("move", ev(340, 100));
  page.drag("up", ev(340, 100));
  await settle();
  assert.deepEqual([log, T.calls], [[], []]);
});

test("the whole song never loops: the loop is turned off before it starts", async () => {
  for (const [end, sends] of [[100, true], [60, false]]) {
    const T = fakeTouch([["/touch/api/practice/state", IDLE]]);
    install(T);
    const page = P.practicePage(CONFIG);
    page.phase = "setup"; page.endPoint = end; page.loop = true;
    page.start();
    await until(() => T.calls.some((c) => settingName(c) === "start_learning_song"));
    assert.equal(T.calls.some((c) => settingName(c) === "change_learning_loop"), sends);
  }
});

test("a song that ended by itself always gives the summary, with its statistics", async () => {
  const T = fakeTouch([["/touch/api/me/run", { ok: true, data: { plays: 3, today: 2, last_accuracy: 85 } }],
    ["/touch/api/practice/state", { ok: true, data: { running: true, busy: true } }]]);
  const { page } = playing(T);
  let state = { running: true, busy: true, practice: 0, hands: 0, idx: 1, end_idx: 50 };
  page.useLive({ update() {}, finish() {}, halt() {}, sectionNotes: () => 18 });
  T.api = ((api) => (path, body) => path.startsWith("/touch/api/practice/state")
    ? Promise.resolve({ ok: true, data: state }) : api(path, body))(T.api);
  page.pollPlaying();
  await settle();
  state = { ...state, running: false, busy: false, ended: true, mistakes_total: 2, score: 40, start_point: 0, end_point: 100 };
  await until(() => page.phase === "summary" && page.sumStats);
  assert.equal(page.accuracy(), 90);
  assert.equal(page.lastTimeText(), "La última vez: 85 %");
  assert.equal(page.bestText(), "40");
});

test("the usual hand gives way, only this time, in a song that has nothing for it", async () => {
  const T = fakeTouch([
    ["/touch/api/song_notes", { ok: true, data: { notes: [{ i: 0, t: 0, n: 60, h: "R" }], bars: [], duration: 5 } }],
    ["/touch/api/practice/state", IDLE],
    ["/api/get_learning_status", { ok: true, data: { hands: 2, practice: 0, set_tempo: 100 } }],
  ]);
  install(T);
  const page = P.practicePage(CONFIG);
  page.load();
  await until(() => page.phase === "setup");
  await settle();
  assert.equal(page.hands, 0);
  assert.ok(T.calls.some((c) => settingName(c) === "change_hands" && c.endsWith("&once=1")));
});

test("a tap shows the buttons, another hides them, a drag does neither", async () => {
  const T = fakeTouch([]);
  T.api = () => Promise.resolve({ ok: true, data: { seek: 1 } });
  const { page, ev } = playing(T);
  page.tapScreen(); assert.equal(page.controls, true);
  page.tapScreen(); assert.equal(page.controls, false);
  page.drag("down", ev(300)); page.drag("move", ev(200)); page.drag("up", ev(200));
  page.tapScreen(); assert.equal(page.controls, false);
  page.tapScreen(); assert.equal(page.controls, true);
  page.tapScreen();
});

test("fitStaff: big when the notes stay near the staves, smaller for ledger lines, wider for fast songs", () => {
  const S = require("../../webinterface/static/touch/staff.js");
  const song = (ns, dt) => ({ notes: ns.map((n, i) => ({ i, t: i * dt, d: dt, n, h: n < 60 ? "L" : "R" })), bars: [], duration: 9 });
  const easy = P.fitStaff(S, song([48, 60, 64, 67], 0.5), 384), high = P.fitStaff(S, song([28, 60, 96], 0.5), 384);
  assert.ok(easy.sp >= 20 && easy.sp > high.sp, JSON.stringify([easy, high]));
  assert.ok(P.fitStaff(S, song([60, 62, 64, 65], 0.1), 384).pps > easy.pps);
});

test("the score is not drawn until its place has a size", async () => {
  const T = fakeTouch([["/touch/api/practice/state", IDLE]]);
  install(T);
  const frames = [];
  globalThis.requestAnimationFrame = (f) => frames.push(f);
  const page = P.practicePage(CONFIG), log = [];
  page.useLive({ prepare: () => log.push("prepare"), begin: () => log.push("begin"), update() {}, halt() {} });
  page.$refs = { staffView: { clientHeight: 0 } };
  page.startPlaying({});
  frames.shift()(); frames.shift()();
  assert.deepEqual(log, []);              // still hidden: it would come out tiny and cut
  page.$refs.staffView.clientHeight = 388;
  frames.shift()();
  assert.deepEqual(log, ["prepare", "begin"]);
  page.phase = "setup";
  await settle();
});

test("clock: m:ss", () => {
  const live = require("../../webinterface/static/touch/practice_live.js");
  assert.deepEqual([0, 9.99, 60, 605].map(live.clock), ["0:00", "0:09", "1:00", "10:05"]);
});
