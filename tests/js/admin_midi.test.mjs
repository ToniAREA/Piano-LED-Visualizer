// Pure-function tests for webinterface/static/touch/admin_midi.js (run with `node --test tests/js/*.test.mjs`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const M = require("../../webinterface/static/touch/admin_midi.js");

test("portLabel drops the trailing ALSA id but keeps the rest", () => {
  assert.equal(M.portLabel("Roland FP-30X:Roland FP-30X MIDI 1 20:0"), "Roland FP-30X:Roland FP-30X MIDI 1");
  assert.equal(M.portLabel("rtpmidi Raspberry"), "rtpmidi Raspberry");
  assert.equal(M.portLabel("Yamaha 24:1"), "Yamaha");
  assert.equal(M.portLabel("12:0"), "12:0");
  assert.equal(M.portLabel(null), "");
});

test("readPorts validates every value", () => {
  const s = M.readPorts({ ports_list: ["a", "a", "", 5, "b"], piano_port: "a", computer_port: null,
    midi_mode: "nope", suppress_computer_control: "1", forward_piano_to_computer: "0", midi_logging: "true" });
  assert.deepEqual(s.ports, ["a", "b"]);
  assert.equal(s.piano, "a");
  assert.equal(s.computer, "");
  assert.equal(s.mode, "light_show");
  assert.equal(s.suppress, true);
  assert.equal(s.forward, false);
  assert.equal(s.logging, true);
  assert.equal(M.readPorts(undefined).ports.length, 0);
  assert.equal(M.readPorts({ midi_mode: "learning" }).mode, "learning");
});

test("pianoHint explains an empty or missing piano", () => {
  const none = M.readPorts({ ports_list: [], piano_port: "FP-30" });
  assert.match(M.pianoHint(none), /No veo el piano\. Comprueba el cable USB y que el piano esté encendido/);
  const gone = M.readPorts({ ports_list: ["Otro"], piano_port: "FP-30" });
  assert.match(M.pianoHint(gone), /No veo el piano/);
  const unset = M.readPorts({ ports_list: ["Otro"], piano_port: "" });
  assert.match(M.pianoHint(unset), /Elige el piano/);
  const ok = M.readPorts({ ports_list: ["FP-30"], piano_port: "FP-30" });
  assert.equal(M.pianoHint(ok), "");
});

test("noteName names MIDI notes", () => {
  assert.equal(M.noteName(60), "Do4");
  assert.equal(M.noteName(61), "Do#4");
  assert.equal(M.noteName(21), "La0");
  assert.equal(M.noteName("x"), "x");
  assert.equal(M.noteName(300), "300");
});

test("parseEvent splits the source", () => {
  assert.deepEqual(M.parseEvent("midi_event[piano] note_on note=60"), { source: "piano", body: "note_on note=60" });
  assert.deepEqual(M.parseEvent("midi_event[computer] x"), { source: "computer", body: "x" });
  assert.deepEqual(M.parseEvent("midi_event[raro] x"), { source: "other", body: "x" });
  assert.deepEqual(M.parseEvent("midi_eventnote_on note=1"), { source: "other", body: "note_on note=1" });
});

test("describeEvent speaks Spanish", () => {
  assert.equal(M.describeEvent("note_on channel=0 note=60 velocity=100 time=0"), "Nota Do4 pulsada (fuerza 100)");
  assert.equal(M.describeEvent("note_on channel=0 note=60 velocity=0 time=0"), "Nota Do4 soltada");
  assert.equal(M.describeEvent("note_off channel=0 note=62 velocity=64 time=0"), "Nota Re4 soltada");
  assert.equal(M.describeEvent("control_change channel=0 control=64 value=127 time=0"), "Control 64 = 127");
  assert.equal(M.describeEvent("program_change channel=0 program=5 time=0"), "Cambio de sonido 5");
  assert.equal(M.describeEvent("sysex data=(1,2)"), "sysex data=(1,2)");
});

test("makeEvent ignores other websocket messages", () => {
  const now = new Date(2026, 0, 1, 9, 5, 7);
  assert.equal(M.makeEvent("time_update 5", now, 1), null);
  assert.equal(M.makeEvent(42, now, 1), null);
  const ev = M.makeEvent("midi_event[piano] note_on channel=0 note=60 velocity=90 time=0", now, 7);
  assert.equal(ev.id, 7);
  assert.equal(ev.time, "09:05:07");
  assert.equal(ev.sourceText, "Piano");
  assert.equal(ev.text, "Nota Do4 pulsada (fuerza 90)");
});

test("pushEvent puts the newest first and caps the list", () => {
  let list = [];
  for (let i = 0; i < M.MAX_EVENTS + 10; i++) list = M.pushEvent(list, { id: i, source: "piano" });
  assert.equal(list.length, M.MAX_EVENTS);
  assert.equal(list[0].id, M.MAX_EVENTS + 9);
});

test("filterEvents filters by device", () => {
  const l = [{ source: "piano" }, { source: "computer" }, { source: "other" }];
  assert.equal(M.filterEvents(l, "all").length, 3);
  assert.equal(M.filterEvents(l, "piano").length, 1);
  assert.equal(M.filterEvents(l, "computer")[0].source, "computer");
  assert.equal(M.filterEvents(l, "zzz").length, 3);
});
