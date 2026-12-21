/* Admin «MIDI» page (/touch/admin/midi). Pure helpers first (tests/js/admin_midi.test.mjs),
   then the Alpine component adminMidi(), which needs window.Touch from touch.js. */
(function (root) {
  "use strict";

  var MODES = ["light_show", "learning"];
  var MODE_TEXT = {
    light_show: { name: "Luces", hint: "Luces: las teclas que pulsas encienden la tira. Lo que llega del ordenador se ignora." },
    learning: { name: "Aprender", hint: "Aprender: las luces siguen la canción y te dicen qué tecla pulsar. El ordenador manda las notas." }
  };
  var NOTE_NAMES = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"];
  var MAX_EVENTS = 120;
  var FILTERS = ["all", "piano", "computer"];

  /** The port name as the piano shows it: without the trailing ALSA id («FP-30X 20:0» → «FP-30X»). */
  function portLabel(name) {
    var t = String(name == null ? "" : name).replace(/\s+\d+:\d+\s*$/, "").trim();
    return t || String(name == null ? "" : name);
  }

  /** Unique, non-empty port names, in order. */
  function cleanPorts(list) {
    var seen = {}, out = [];
    (Array.isArray(list) ? list : []).forEach(function (n) {
      if (typeof n !== "string" || !n || seen[n]) return;
      seen[n] = true;
      out.push(n);
    });
    return out;
  }

  function truthy(v) { return v === true || v === 1 || v === "1" || v === "true" || v === "True"; }

  /** /api/get_ports → page state, every value validated. */
  function readPorts(d) {
    d = d || {};
    return {
      ports: cleanPorts(d.ports_list),
      piano: typeof d.piano_port === "string" ? d.piano_port : "",
      computer: typeof d.computer_port === "string" ? d.computer_port : "",
      mode: MODES.indexOf(d.midi_mode) >= 0 ? d.midi_mode : "light_show",
      suppress: truthy(d.suppress_computer_control),
      forward: truthy(d.forward_piano_to_computer),
      logging: truthy(d.midi_logging)
    };
  }

  /** Is this port really in the list the system sees? (an empty name never is) */
  function portPresent(name, ports) { return !!name && ports.indexOf(name) >= 0; }

  /** What to tell the user about the piano; "" when all is fine. */
  function pianoHint(state) {
    if (!state.ports.length || !portPresent(state.piano, state.ports)) {
      return state.ports.length && !state.piano
        ? "Elige el piano de la lista."
        : "No veo el piano. Comprueba el cable USB y que el piano esté encendido.";
    }
    return "";
  }

  /** MIDI note number → «Do4» (60 = Do4). */
  function noteName(n) {
    var k = parseInt(n, 10);
    if (isNaN(k) || k < 0 || k > 127) return String(n);
    return NOTE_NAMES[k % 12] + (Math.floor(k / 12) - 1);
  }

  /** «midi_event[piano] note_on channel=0 …» → { source, body } (source "other" when unknown). */
  function parseEvent(raw) {
    var s = String(raw == null ? "" : raw), source = "other", body = s;
    if (s.indexOf("midi_event[") === 0) {
      var end = s.indexOf("]");
      if (end > 0) { source = s.slice("midi_event[".length, end); body = s.slice(end + 1).trim(); }
    } else if (s.indexOf("midi_event") === 0) {
      body = s.slice("midi_event".length).trim();
    }
    if (source !== "piano" && source !== "computer") source = "other";
    return { source: source, body: body };
  }

  function fields(body) {
    var out = {};
    String(body).replace(/(\w+)=(-?\d+)/g, function (_, k, v) { out[k] = parseInt(v, 10); return ""; });
    return out;
  }

  /** «note_on channel=0 note=60 velocity=127 time=0» → «Nota Do4 pulsada (fuerza 127)». */
  function describeEvent(body) {
    var type = String(body).trim().split(/\s+/)[0] || "";
    var f = fields(body);
    if (type === "note_on" && f.velocity === 0) type = "note_off";
    if (type === "note_on" && f.note !== undefined) return "Nota " + noteName(f.note) + " pulsada (fuerza " + f.velocity + ")";
    if (type === "note_off" && f.note !== undefined) return "Nota " + noteName(f.note) + " soltada";
    if (type === "control_change") return "Control " + f.control + " = " + f.value;
    if (type === "program_change") return "Cambio de sonido " + f.program;
    if (type === "pitchwheel") return "Rueda de tono " + f.pitch;
    return String(body).trim();
  }

  var SOURCE_TEXT = { piano: "Piano", computer: "Ordenador", other: "Otro" };

  function pad(n, w) { var s = String(n); while (s.length < (w || 2)) s = "0" + s; return s; }
  function clock(d) { return pad(d.getHours()) + ":" + pad(d.getMinutes()) + ":" + pad(d.getSeconds()); }

  /** A raw websocket message → { id, time, source, sourceText, text } or null when it is not a MIDI event. */
  function makeEvent(raw, now, id) {
    if (typeof raw !== "string" || raw.indexOf("midi_event") !== 0) return null;
    var p = parseEvent(raw);
    return { id: id, time: clock(now || new Date()), source: p.source, sourceText: SOURCE_TEXT[p.source], text: describeEvent(p.body) };
  }

  /** New event first, at most MAX_EVENTS kept. */
  function pushEvent(list, ev) {
    var out = [ev].concat(list);
    if (out.length > MAX_EVENTS) out.length = MAX_EVENTS;
    return out;
  }

  function filterEvents(list, filter) {
    return filter === "all" || FILTERS.indexOf(filter) < 0 ? list : list.filter(function (e) { return e.source === filter; });
  }

  var helpers = {
    MODES: MODES, MODE_TEXT: MODE_TEXT, MAX_EVENTS: MAX_EVENTS, FILTERS: FILTERS,
    portLabel: portLabel, cleanPorts: cleanPorts, readPorts: readPorts, portPresent: portPresent, pianoHint: pianoHint,
    noteName: noteName, parseEvent: parseEvent, describeEvent: describeEvent, makeEvent: makeEvent,
    pushEvent: pushEvent, filterEvents: filterEvents
  };
  root.PLVMidi = helpers;
  if (typeof module !== "undefined") module.exports = helpers;

  // ------------------------------------------------------------------ component
  function adminMidi() {
    var T = root.Touch;
    return {
      ready: false,
      tab: "ports",
      loading: false,
      s: readPorts({}),
      loaded: false,
      events: [],
      filter: "all",
      paused: false,
      socketState: "off",   // off | connecting | on
      _socket: null,
      _seq: 0,
      _q: Promise.resolve(),

      init: function () {
        var self = this;
        // Logging left on by an earlier visit (e.g. the page closed after the session lapsed) slows the piano: switch it off.
        T.adminPageInit(this, function () {
          return self.load().then(function () {
            if (self.s.logging) {
              self.queue(function () { return self.setting("show_midi_events", "0"); }).then(function (ok) {
                if (ok) self.s.logging = false;
              });
            }
          });
        });
        root.addEventListener("pagehide", function () { self.stopWatching(true); });
      },

      // ------------------------------------------------------------ loading
      load: function () {
        var self = this;
        this.loading = true;
        return T.api("/api/get_ports").then(function (res) {
          self.loading = false;
          if (!res.ok) { T.toast(T.errorText(res.data.error)); return; }
          self.s = readPorts(res.data);
          self.loaded = true;
        });
      },
      hint: function () { return this.loaded ? pianoHint(this.s) : ""; },
      modeHint: function () { return MODE_TEXT[this.s.mode].hint; },
      portName: portLabel,
      isPiano: function (n) { return n === this.s.piano; },
      isComputer: function (n) { return n === this.s.computer; },
      modeName: function (m) { return MODE_TEXT[m].name; },

      // ------------------------------------------------------------ sending
      send: function (path) {
        return T.adminGet(path).then(function (res) {
          if (res.ok && res.data.success !== false) return true;
          if (!res.ok && res.data.error === "cancelled") return false;
          T.toast(T.errorText(res.ok ? "" : res.data.error));
          return false;
        });
      },
      setting: function (name, value) {
        return this.send("/api/change_setting?setting_name=" + name + "&value=" + encodeURIComponent(value));
      },
      queue: function (fn) { this._q = this._q.then(fn, fn); return this._q; },
      /** A change that failed: the screen shows the value the piano really has. */
      failed: function () { return this.load(); },

      pickPort: function (role, name) {
        var self = this, key = role === "piano" ? "piano" : "computer";
        if (this.s[key] === name) return;
        this.s[key] = name;
        this.queue(function () { return self.setting(role === "piano" ? "piano_port" : "computer_port", name); })
          .then(function (ok) { if (!ok) self.failed(); else self.load(); });
      },
      pickMode: function (mode) {
        var self = this;
        if (this.s.mode === mode) return;
        this.s.mode = mode;
        this.queue(function () { return self.setting("midi_mode", mode); })
          .then(function (ok) { if (!ok) self.failed(); });
      },
      switchMode: function () {
        var self = this;
        this.queue(function () { return self.send("/api/switch_ports"); })
          .then(function () { return self.load(); });
      },
      toggle: function (key, setting) {
        var self = this, value = !this.s[key];
        this.s[key] = value;
        this.queue(function () { return self.setting(setting, value ? "1" : "0"); })
          .then(function (ok) { if (!ok) self.failed(); });
      },
      restartRtp: function () {
        var self = this;
        T.confirmAsk({
          title: "¿Reiniciar la conexión por red?",
          text: "Se corta un momento la conexión MIDI por Wi-Fi (RTP-MIDI) con el ordenador y se vuelve a crear. El piano por cable no se toca.",
          okLabel: "Reiniciar", danger: true
        }).then(function (yes) {
          if (!yes) return;
          return self.queue(function () { return self.setting("restart_rtp", "0"); }).then(function (ok) {
            if (ok) T.toast("Reiniciando la conexión por red");
          });
        });
      },

      // ------------------------------------------------------------ monitor
      setTab: function (name) {
        var self = this;
        if (this.tab === "monitor" && name !== "monitor") this.stopWatching(false);
        this.tab = name;
        if (name === "ports") this.load();
        if (name === "monitor") { this.load().then(function () { if (self.s.logging && !self._socket) self.openSocket(); }); }
      },
      watching: function () { return this.s.logging; },
      startWatching: function () {
        var self = this;
        this.paused = false;
        this.queue(function () { return self.setting("show_midi_events", "1"); }).then(function (ok) {
          if (!ok) return;
          self.s.logging = true;
          self.openSocket();
        });
      },
      /** Stop the monitor: close the socket and (it slows the piano down) switch the logging off. */
      stopWatching: function (leaving) {
        this.closeSocket();
        if (!this.s.logging) return;
        this.s.logging = false;
        if (leaving) {
          try { root.fetch("/api/change_setting?setting_name=show_midi_events&value=0", { credentials: "same-origin", keepalive: true }); } catch (e) { /* page is closing */ }
          return;
        }
        var self = this;
        this.queue(function () { return self.setting("show_midi_events", "0"); });
      },
      openSocket: function () {
        var self = this;
        this.closeSocket();
        if (typeof root.WebSocket === "undefined") return;
        this.socketState = "connecting";
        var sock;
        try { sock = new root.WebSocket("ws://" + root.location.hostname + ":8765/learning"); } catch (e) { this.socketState = "off"; return; }
        this._socket = sock;
        sock.addEventListener("open", function () { self.socketState = "on"; });
        sock.addEventListener("message", function (m) {
          if (self.paused) return;
          var ev = makeEvent(m.data, new Date(), ++self._seq);
          if (ev) self.events = pushEvent(self.events, ev);
        });
        sock.addEventListener("close", function () { if (self._socket === sock) { self._socket = null; self.socketState = "off"; } });
        sock.addEventListener("error", function () { if (self._socket === sock) self.socketState = "off"; });
      },
      closeSocket: function () {
        var sock = this._socket;
        this._socket = null;
        this.socketState = "off";
        if (sock) { try { sock.close(); } catch (e) { /* already closed */ } }
      },
      shown: function () { return filterEvents(this.events, this.filter); },
      clearEvents: function () { this.events = []; },
      togglePause: function () { this.paused = !this.paused; }
    };
  }

  if (typeof window !== "undefined") window.adminMidi = adminMidi;
})(typeof window !== "undefined" ? window : globalThis);
