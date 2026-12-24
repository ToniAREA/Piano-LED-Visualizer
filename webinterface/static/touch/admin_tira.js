/* Admin «Tira LED» page (/touch/admin/tira). Pure helpers first (tests/js/admin_tira.test.mjs),
   then the Alpine component adminTira(), which needs window.Touch from touch.js. */
(function (root) {
  "use strict";

  // Value ranges (the old web page and /api/change_setting accept these).
  var FIELDS = {
    led_count:      { setting: "led_count",      min: 1,    max: 1000, dec: 0, step: 1,   big: 10, staged: true },
    leds_per_meter: { setting: "leds_per_meter", min: 1,    max: 255,  dec: 0, step: 1,   big: 10 },
    shift:          { setting: "shift",          min: -255, max: 255,  dec: 0, step: 1,   big: 10 },
    gamma:          { setting: "led_gamma",      min: 0.1,  max: 10,   dec: 1, step: 0.1, big: 1 },
    backlight:      { setting: "backlight_brightness", min: 0, max: 100, dec: 0, step: 5, big: 20 },
    // Power estimate (read from /api/get_led_power). The backend only checks «is a number»; these ranges are sensible limits.
    ma_per_channel: { setting: "led_ma_per_channel", min: 1, max: 60, dec: 0, step: 1,   big: 0, power: true },
    idle_ma:        { setting: "led_idle_ma",        min: 0, max: 10, dec: 1, step: 0.5, big: 0, power: true },
    supply_voltage: { setting: "led_supply_voltage", min: 3, max: 24, dec: 1, step: 0.5, big: 0, power: true }
  };
  var OFFSET_KEY = { min: 0, max: 255 };      // «tecla nº» (nota MIDI − 20)
  var OFFSET_MOVE = { min: -255, max: 255 };  // cuántas luces se mueve
  var NOTE_BASE = 20;
  var PINS = ["12", "13", "18", "19"];

  function clamp(v, min, max) { return Math.max(min, Math.min(max, v)); }

  function round(v, dec) {
    var f = Math.pow(10, dec || 0);
    return Math.round(v * f) / f;
  }

  /** v moved by delta, rounded to dec decimals (no 0.30000000000000004) and kept inside min..max. */
  function stepValue(v, delta, min, max, dec) {
    return clamp(round(Number(v) + delta, dec), min, max);
  }

  /** Spanish display: decimal comma, no trailing noise. */
  function formatNumber(v, dec) {
    var n = Number(v);
    if (isNaN(n)) return "–";
    return round(n, dec || 0).toFixed(dec || 0).replace(".", ",");
  }

  /** Text typed by the user («2,8», «2.8», « -12 ») → number in range, or null when not a number. */
  function parseNumberInput(text, min, max, dec) {
    var t = String(text == null ? "" : text).trim().replace(",", ".");
    if (!/^-?\d+(\.\d+)?$/.test(t)) return null;
    return clamp(round(parseFloat(t), dec), min, max);
  }

  function toInt(v, fallback) {
    var n = parseInt(v, 10);
    return isNaN(n) ? fallback : n;
  }

  function toFloat(v, fallback) {
    var n = parseFloat(v);
    return isNaN(n) ? fallback : n;
  }

  /** "#aabbcc" or "AABBCC" → "AABBCC" ("" when it is not a colour). */
  function hexOf(color) {
    var h = String(color || "").replace("#", "").toUpperCase();
    return /^[0-9A-F]{6}$/.test(h) ? h : "";
  }

  /** note_offsets from /api/get_settings (JSON text or list) → [[note, move], …] of integers. */
  function parseOffsets(raw) {
    var list = raw;
    if (typeof raw === "string") {
      try { list = JSON.parse(raw); } catch (e) { return []; }
    }
    if (!Array.isArray(list)) return [];
    var out = [];
    list.forEach(function (pair) {
      if (!Array.isArray(pair) || pair.length < 2) return;
      var note = parseInt(pair[0], 10), move = parseInt(pair[1], 10);
      if (!isNaN(note) && !isNaN(move)) out.push([note, move]);
    });
    return out;
  }

  function keyOfNote(note) { return note - NOTE_BASE; }
  function noteOfKey(key) { return key + NOTE_BASE; }

  /** The "second_value" the server wants to rewrite offset i: "note,move". */
  function offsetPair(key, move) { return noteOfKey(key) + "," + move; }

  /** Map /api/get_settings to the page state (every value validated, safe defaults). */
  function readSettings(d) {
    d = d || {};
    var skipped = ["None", "Normal", "Finger-based"].indexOf(d.skipped_notes) >= 0 ? d.skipped_notes : "None";
    var sides = ["Off", "Main", "RGB"].indexOf(d.sides_color_mode) >= 0 ? d.sides_color_mode : "Off";
    var pin = PINS.indexOf(String(d.led_pin)) >= 0 ? String(d.led_pin) : "";
    return {
      led_count: clamp(toInt(d.led_count, 176), FIELDS.led_count.min, FIELDS.led_count.max),
      leds_per_meter: clamp(toInt(d.leds_per_meter, 144), FIELDS.leds_per_meter.min, FIELDS.leds_per_meter.max),
      shift: clamp(toInt(d.led_shift, 0), FIELDS.shift.min, FIELDS.shift.max),
      reverse: toInt(d.led_reverse, 0) === 1 ? 1 : 0,
      gamma: clamp(round(toFloat(d.led_gamma, 1), 1), FIELDS.gamma.min, FIELDS.gamma.max),
      backlight: clamp(toInt(d.backlight_brightness, 0), 0, 100),
      backlightColor: hexOf(d.backlight_color),
      idleOff: String(d.disable_backlight_on_idle) === "1",
      sidesMode: sides,
      sidesColor: hexOf(d.sides_color),
      skipped: skipped,
      pin: pin,
      offsets: parseOffsets(d.note_offsets),
      // Power-estimate steppers (their real values come from /api/get_led_power, see loadPower)
      ma_per_channel: readPowerSettings(d).ma_per_channel,
      idle_ma: readPowerSettings(d).idle_ma,
      supply_voltage: readPowerSettings(d).supply_voltage
    };
  }

  /** What the auto-align wizard shows for a status from /api/led_calibration. */
  function calibStep(status) {
    var s = status || {};
    var result = s.result || null;
    var out = { kind: "lowest", title: "", hint: "", progress: "", canSkip: false, canUndo: !!s.can_undo, canSave: !!result };
    if (s.phase === "highest") {
      out.kind = "highest";
      out.title = "Ahora pulsa la tecla de más a la derecha";
      out.hint = "La más aguda, la última del piano.";
    } else if (s.phase === "sweep") {
      out.kind = "sweep";
      out.title = "Pulsa la tecla que está justo debajo de la luz encendida";
      out.hint = "Si no hay ninguna tecla debajo de esa luz, toca «No hay tecla».";
      out.progress = "Luz " + s.led + " · paso " + s.step + " de " + s.steps;
      out.canSkip = true;
    } else if (s.phase === "done") {
      if (result) {
        out.kind = "done";
        out.title = "¡Listo! Ya sé dónde está cada tecla";
        out.hint = "Pulsa cualquier tecla para ver qué luz se enciende y, si te gusta, toca Guardar.";
      } else {
        out.kind = "failed";
        out.title = "Las pulsaciones no cuadran";
        out.hint = "Revisa la cantidad de luces y las luces por metro. Luego vuelve a empezar.";
      }
    } else {
      out.title = "Pulsa la tecla de más a la izquierda";
      out.hint = "La más grave, la primera del piano.";
    }
    return out;
  }

  /** Summary lines of a finished calibration result. */
  function resultLines(result) {
    if (!result) return [];
    var lines = [
      "Sentido: " + (result.reverse === 1 ? "invertido" : "normal"),
      "Desplazamiento: " + formatNumber(result.shift, 0),
      "Ajustes por tecla: " + (result.note_offsets ? result.note_offsets.length : 0)
    ];
    if (result.suggested_leds_per_meter) {
      lines.push("Las luces por metro no cuadran con la tira. Medido: unas " + result.suggested_leds_per_meter + ".");
    }
    return lines;
  }

  /** Line under «Consumo» from /api/get_led_power. */
  function powerText(d) {
    if (!d || d.led_current_a === undefined) return "No disponible";
    return formatNumber(d.led_current_a, 2) + " A · " + formatNumber(d.led_power_w, 1) + " W" +
      (d.led_current_max_a !== undefined ? " (máximo posible " + formatNumber(d.led_current_max_a, 1) + " A)" : "");
  }

  /** Power-estimate settings from /api/get_led_power → the three stepper values (defaults like the backend). */
  function readPowerSettings(d) {
    d = d || {};
    function pick(key, raw, fallback) {
      var f = FIELDS[key];
      return clamp(round(toFloat(raw, fallback), f.dec), f.min, f.max);
    }
    return {
      ma_per_channel: pick("ma_per_channel", d.led_ma_per_channel, 20),
      idle_ma: pick("idle_ma", d.led_idle_ma, 1),
      supply_voltage: pick("supply_voltage", d.led_supply_voltage, 5)
    };
  }

  var helpers = {
    FIELDS: FIELDS, OFFSET_KEY: OFFSET_KEY, OFFSET_MOVE: OFFSET_MOVE, PINS: PINS,
    clamp: clamp, stepValue: stepValue, formatNumber: formatNumber, parseNumberInput: parseNumberInput,
    hexOf: hexOf, parseOffsets: parseOffsets, keyOfNote: keyOfNote, noteOfKey: noteOfKey, offsetPair: offsetPair,
    readSettings: readSettings, readPowerSettings: readPowerSettings, calibStep: calibStep, resultLines: resultLines, powerText: powerText
  };
  root.PLVTira = helpers;
  if (typeof module !== "undefined") module.exports = helpers;

  // ------------------------------------------------------------------ component
  var CALIB_POLL_MS = 500;
  var POWER_POLL_MS = 2000;
  var RESTART_POLL_MS = 3000;
  var RESTART_GIVE_UP_MS = 120000;

  function adminTira() {
    var T = root.Touch;
    return {
      ready: false,
      F: FIELDS,
      tab: "size",
      colors: [],
      v: readSettings({}),
      saved: { led_count: 176 },
      power: null,
      _powerRead: false,
      restarting: false,
      testing: false,
      _testTimer: null,
      wiz: { open: false, stage: "intro", status: null, busy: false },
      _q: Promise.resolve(),
      _sent: {},
      _calibTimer: null,
      _powerTimer: null,

      init: function () {
        this.colors = T.lightColors(this.$el);
        T.adminPageInit(this, this.load);
        var self = this;
        root.addEventListener("pagehide", function () {     // leaving the page ends the test
          if (self.testing && root.navigator.sendBeacon) {
            root.navigator.sendBeacon("/touch/api/admin/strip_test", new Blob(['{"on":false}'], { type: "application/json" }));
          }
        });
      },
      /** «Probar la tira»: a wave of every colour over the whole strip; it ends by itself. */
      testStrip: function (on) {
        var self = this;
        clearTimeout(this._testTimer);
        return T.adminCall("/touch/api/admin/strip_test", { on: on }).then(function (res) {
          self.testing = on && res.ok;
          if (self.testing) self._testTimer = setTimeout(function () { self.testing = false; }, res.data.seconds * 1000);
          if (!res.ok && res.data.error !== "cancelled") T.toast(T.errorText(res.data.error));
        });
      },

      // ------------------------------------------------------------ loading
      load: function () {
        var self = this;
        return T.api("/api/get_settings").then(function (res) {
          if (!res.ok) { T.toast(T.errorText(res.data.error)); return; }
          var prev = self.v;
          self.v = readSettings(res.data);
          // get_settings doesn't carry the power-estimate values: keep what loadPower read
          self.v.ma_per_channel = prev.ma_per_channel; self.v.idle_ma = prev.idle_ma; self.v.supply_voltage = prev.supply_voltage;
          self.saved.led_count = self.v.led_count;
          self._sent = {};
        });
      },
      loadPower: function () {
        var self = this;
        return T.api("/api/get_led_power").then(function (res) {
          self.power = res.ok ? powerText(res.data) : "No disponible";
          // The three steppers take their values once; later polls only refresh the estimate (don't fight a tap).
          if (res.ok && !self._powerRead && res.data.led_ma_per_channel !== undefined) {
            var p = readPowerSettings(res.data);
            self.v.ma_per_channel = p.ma_per_channel; self.v.idle_ma = p.idle_ma; self.v.supply_voltage = p.supply_voltage;
            self._powerRead = true;
          }
        });
      },
      setTab: function (name) {
        this.tab = name;
        clearInterval(this._powerTimer);
        this._powerTimer = null;
        if (name === "advanced") {
          var self = this;
          this.loadPower();
          this._powerTimer = setInterval(function () { self.loadPower(); }, POWER_POLL_MS);
        }
      },

      // ------------------------------------------------------------ sending
      /** GET a guarded endpoint; true on success. PIN cancelled: silent. Other errors: toast. */
      send: function (path) {
        return T.adminGet(path).then(function (res) {
          if (res.ok && res.data.success !== false) return true;
          if (!res.ok && res.data.error === "cancelled") return false;
          T.toast(T.errorText(res.ok ? "" : res.data.error));
          return false;
        });
      },
      setting: function (name, value, second) {
        return this.send("/api/change_setting?setting_name=" + name + "&value=" + encodeURIComponent(value) +
          (second === undefined ? "" : "&second_value=" + encodeURIComponent(second)));
      },
      /** Run fn after every earlier send (one request at a time); resolves fn's result. */
      queue: function (fn) {
        this._q = this._q.then(fn, fn);
        return this._q;
      },
      /** A change that failed: say so (send already toasted) and show the value the piano really has. */
      failed: function () { this._powerRead = false; return Promise.all([this.load(), this.loadPower()]); },

      // ------------------------------------------------------------ numbers
      fmt: function (key) { return formatNumber(this.v[key], FIELDS[key].dec); },
      bump: function (key, delta) {
        var f = FIELDS[key];
        this.setNum(key, stepValue(this.v[key], delta, f.min, f.max, f.dec));
      },
      typeIn: function (key, label) {
        var self = this, f = FIELDS[key];
        T.requestText({
          title: label + " (entre " + formatNumber(f.min, f.dec) + " y " + formatNumber(f.max, f.dec) + ")",
          symbols: true, max: 6, value: "",
          submit: function (text) {
            return parseNumberInput(text, f.min, f.max, f.dec) === null ? "Escribe un número" : null;
          }
        }).then(function (text) {
          if (text === null) return;
          self.setNum(key, parseNumberInput(text, f.min, f.max, f.dec));
        });
      },
      setNum: function (key, next) {
        var self = this, f = FIELDS[key];
        if (next === null || next === this.v[key]) return;
        this.v[key] = next;
        if (f.staged) return;  // led_count waits for «Aplicar»
        this.queue(function () {
          var value = self.v[key];
          if (self._sent[key] === value) return true;
          return self.setting(f.setting, value).then(function (ok) {
            if (ok) { self._sent[key] = value; if (f.power) self.loadPower(); } else self.failed();
            return ok;
          });
        });
      },
      countDirty: function () { return this.v.led_count !== this.saved.led_count; },
      applyCount: function () {
        var self = this;
        T.confirmAsk({
          title: "¿Cambiar la cantidad de luces?",
          text: "La tira se vuelve a configurar y se apaga un momento. Después conviene revisar el alineado.",
          okLabel: "Cambiar", danger: true
        }).then(function (yes) {
          if (!yes) { self.v.led_count = self.saved.led_count; return; }
          return self.queue(function () { return self.setting("led_count", self.v.led_count); }).then(function (ok) {
            if (ok) { self.saved.led_count = self.v.led_count; T.toast("Cantidad de luces guardada"); }
            else self.failed();
          });
        });
      },
      undoCount: function () { this.v.led_count = this.saved.led_count; },
      setReverse: function (value) {
        var self = this;
        if (value === this.v.reverse) return;
        T.confirmAsk({
          title: "¿Girar el sentido de la tira?",
          text: "Las luces se pondrán al revés: la primera pasa a ser la última. Úsalo si las notas salen de derecha a izquierda.",
          okLabel: "Girar", danger: true
        }).then(function (yes) {
          if (!yes) return;
          return self.queue(function () { return self.setting("reverse", value); }).then(function (ok) {
            if (ok) self.v.reverse = value; else self.failed();
          });
        });
      },

      // ------------------------------------------------------------ choices and colours
      choose: function (key, setting, value) {
        var self = this;
        if (this.v[key] === value) return;
        var before = this.v[key];
        this.v[key] = value;
        this.queue(function () { return self.setting(setting, value); }).then(function (ok) {
          if (!ok) { self.v[key] = before; self.failed(); }
        });
      },
      setIdleOff: function (on) {
        var self = this;
        if (this.v.idleOff === on) return;
        this.v.idleOff = on;
        this.queue(function () { return self.setting("disable_backlight_on_idle", on ? "true" : "false"); })
          .then(function (ok) { if (!ok) self.failed(); });
      },
      pickColor: function (key, setting, c) {
        var self = this;
        var before = this.v[key];
        this.v[key] = c.hex;
        this.queue(function () { return self.setting(setting, c.hex); }).then(function (ok) {
          if (!ok) { self.v[key] = before; self.failed(); }
        });
      },
      setGamma: function (g) { this.setNum("gamma", g); },
      setPin: function (pin) {
        var self = this;
        if (pin === this.v.pin) return;
        T.confirmAsk({
          title: "¿Cambiar el pin de la tira?",
          text: "Solo si has movido el cable de datos a otro pin. El programa se reinicia y tarda menos de un minuto.",
          okLabel: "Cambiar y reiniciar", danger: true
        }).then(function (yes) {
          if (!yes) return;
          return T.adminGet("/api/change_setting?setting_name=led_pin&value=" + encodeURIComponent(pin)).then(function (res) {
            if (res.ok && res.data.success !== false) { self.v.pin = pin; self.waitRestart(); return; }
            if (!res.ok && res.data.error === "cancelled") return;
            T.toast(T.errorText(res.ok ? "" : res.data.error));
            self.failed();
          });
        });
      },
      /** The program restarts: wait until it stops answering and answers again, then reload the page. */
      waitRestart: function () {
        var self = this, started = Date.now(), wentDown = false;
        this.restarting = true;
        (function poll() {
          T.api("/touch/api/admin/status").then(function (res) {
            if (!res.ok) wentDown = true;
            var back = res.ok && (wentDown || Date.now() - started > 15000);
            if (back || Date.now() - started > RESTART_GIVE_UP_MS) { window.location.reload(); return; }
            setTimeout(poll, RESTART_POLL_MS);
          });
        })();
      },
      cleanStrip: function () {
        var self = this;
        T.confirmAsk({
          title: "¿Limpiar la tira?",
          text: "Se apagan todas las luces de la tira ahora mismo.",
          okLabel: "Limpiar"
        }).then(function (yes) {
          if (!yes) return;
          return self.queue(function () { return self.setting("clean_ledstrip", 0); }).then(function (ok) {
            if (ok) T.toast("Tira limpia");
          });
        });
      },

      // ------------------------------------------------------------ note offsets
      offsetKey: function (i) { return keyOfNote(this.v.offsets[i][0]); },
      bumpOffset: function (i, which, delta) {
        var self = this, pair = this.v.offsets[i];
        if (!pair) return;
        var key = keyOfNote(pair[0]), move = pair[1];
        if (which === "key") key = stepValue(key, delta, OFFSET_KEY.min, OFFSET_KEY.max, 0);
        else move = stepValue(move, delta, OFFSET_MOVE.min, OFFSET_MOVE.max, 0);
        this.writeOffset(i, key, move);
      },
      typeOffset: function (i, which) {
        var self = this, pair = this.v.offsets[i];
        if (!pair) return;
        var r = which === "key" ? OFFSET_KEY : OFFSET_MOVE;
        T.requestText({
          title: (which === "key" ? "Número de tecla" : "Cuántas luces se mueve") +
            " (entre " + r.min + " y " + r.max + ")",
          symbols: true, max: 4, value: "",
          submit: function (text) { return parseNumberInput(text, r.min, r.max, 0) === null ? "Escribe un número" : null; }
        }).then(function (text) {
          if (text === null) return;
          var n = parseNumberInput(text, r.min, r.max, 0);
          if (which === "key") self.writeOffset(i, n, pair[1]); else self.writeOffset(i, keyOfNote(pair[0]), n);
        });
      },
      writeOffset: function (i, key, move) {
        var self = this, pair = this.v.offsets[i];
        if (!pair || (noteOfKey(key) === pair[0] && move === pair[1])) return;
        pair[0] = noteOfKey(key);
        pair[1] = move;
        this.queue(function () {
          var p = self.v.offsets[i];
          if (!p) return true;
          return self.setting("update_note_offset", i, offsetPair(keyOfNote(p[0]), p[1]));
        }).then(function (ok) { if (!ok) self.failed(); });
      },
      addOffset: function (atEnd) {
        var self = this;
        this.queue(function () { return self.setting(atEnd ? "append_note_offset" : "add_note_offset", 0); })
          .then(function (ok) { return ok ? self.load() : null; });
      },
      removeOffset: function (i) {
        var self = this;
        T.confirmAsk({
          title: "¿Quitar este ajuste?",
          text: "La luz de esas teclas vuelve a su sitio de antes.",
          okLabel: "Quitar", danger: true
        }).then(function (yes) {
          if (!yes) return;
          return self.queue(function () { return self.setting("remove_note_offset", i); }).then(function (ok) {
            return self.load();
          });
        });
      },

      // ------------------------------------------------------------ auto-align wizard
      openWizard: function () {
        this.wiz = { open: true, stage: "intro", status: null, busy: false };
      },
      calib: function (action) {
        return T.adminGet("/api/led_calibration?action=" + action);
      },
      startWizard: function () {
        clearTimeout(this._testTimer);
        this.testing = false;
        var self = this;
        this.wiz.busy = true;
        this.calib("start").then(function (res) {
          self.wiz.busy = false;
          if (!res.ok || res.data.active !== true) {
            if (!(res.data && res.data.error === "cancelled")) T.toast(T.errorText(res.ok ? "" : res.data.error));
            return;
          }
          self.wiz.stage = "run";
          self.wiz.status = res.data;
          self.pollWizard(0);
        });
      },
      /** Keep asking: the piano gives up if the page stops polling. */
      pollWizard: function (misses) {
        var self = this;
        clearTimeout(this._calibTimer);
        this._calibTimer = setTimeout(function () {
          if (!self.wiz.open || self.wiz.stage !== "run") return;
          self.calib("status").then(function (res) {
            if (!self.wiz.open || self.wiz.stage !== "run") return;
            if (!res.ok) {
              if (misses >= 3) { self.closeWizard(); T.toast(T.errorText(res.data.error)); return; }
              self.pollWizard(misses + 1);
              return;
            }
            if (res.data.active !== true) {
              self.closeWizard();
              T.toast("El alineado se ha cancelado");
              return;
            }
            self.wiz.status = res.data;
            self.pollWizard(0);
          });
        }, CALIB_POLL_MS);
      },
      wizAction: function (action) {
        var self = this;
        if (this.wiz.busy) return;
        this.wiz.busy = true;
        this.calib(action).then(function (res) {
          self.wiz.busy = false;
          if (!res.ok) { if (res.data.error !== "cancelled") T.toast(T.errorText(res.data.error)); return; }
          if (action === "save") {
            self.closeWizard();
            if (res.data.saved) { T.toast("Alineado guardado"); self.load(); }
            else T.toast("No se ha podido guardar el alineado");
            return;
          }
          if (action === "cancel") { self.closeWizard(); return; }
          if (res.data.active === true) self.wiz.status = res.data;
        });
      },
      cancelWizard: function () {
        if (this.wiz.stage === "run") this.wizAction("cancel"); else this.closeWizard();
      },
      closeWizard: function () {
        clearTimeout(this._calibTimer);
        this.wiz = { open: false, stage: "intro", status: null, busy: false };
      },
      step: function () { return calibStep(this.wiz.status); },
      resultText: function () { return resultLines(this.wiz.status && this.wiz.status.result); }
    };
  }

  if (typeof window !== "undefined") window.adminTira = adminTira;
})(typeof window !== "undefined" ? window : globalThis);
