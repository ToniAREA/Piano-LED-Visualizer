/* Admin «Luces avanzadas» page (/touch/admin/luces/mas). Pure helpers first
   (tests/js/admin_luces_mas.test.mjs), then the Alpine component adminLucesMas(), which needs
   window.Touch from touch.js. Sections: Color · Al pulsar · Fondo y lados · Sin tocar · Presets. */
(function (root) {
  "use strict";

  // ------------------------------------------------------------------ constants
  var COLOR_MODES = [
    { id: "Single",         label: "Un color" },
    { id: "Multicolor",     label: "Multicolor" },
    { id: "Rainbow",        label: "Arcoíris" },
    { id: "VelocityRainbow", label: "Arcoíris por fuerza" },
    { id: "Speed",          label: "Velocidad" },
    { id: "Gradient",       label: "Degradado" },
    { id: "Scale",          label: "Escala" }
  ];
  var MODE_TEXT = {
    Single: "Todas las teclas se encienden del mismo color.",
    Multicolor: "Cada zona del teclado tiene su color. Tú eliges las zonas.",
    Rainbow: "El color depende de la tecla: de graves a agudos recorre los colores.",
    VelocityRainbow: "El color depende de lo fuerte que pulses: suave un color, fuerte otro.",
    Speed: "El color cambia según lo rápido que toques: despacio un color, deprisa otro.",
    Gradient: "Las luces pasan poco a poco de un color a otro a lo largo del teclado.",
    Scale: "Las teclas de una escala musical van de un color y las demás de otro."
  };
  // Which parameter blocks each mode shows (the template asks showParam(id)).
  var MODE_PARAMS = {
    Single: ["color"],
    Multicolor: ["multicolor"],
    Rainbow: ["rainbow_colormap", "rainbow_offset", "rainbow_scale", "rainbow_timeshift"],
    VelocityRainbow: ["velocityrainbow_colormap", "velocityrainbow_offset", "velocityrainbow_scale", "velocityrainbow_curve"],
    Speed: ["slowest", "fastest", "speed_max_notes", "speed_period_in_seconds"],
    Gradient: ["gradStart", "gradEnd"],
    Scale: ["scale_key", "inScale", "notInScale"]
  };

  var LIGHT_MODES = [
    { id: "Normal",   label: "Normal" },
    { id: "Fading",   label: "Se desvanece" },
    { id: "Velocity", label: "Fuerza" },
    { id: "Pedal",    label: "Pedal" },
    { id: "Pulse",    label: "Pulso" }
  ];
  var LIGHT_TEXT = {
    Normal: "La luz está encendida mientras mantienes la tecla y se apaga al soltarla.",
    Fading: "Al soltar la tecla, la luz se va apagando poco a poco.",
    Velocity: "Cuanto más fuerte pulses, más tarda la luz en apagarse.",
    Pedal: "Con el pedal pisado las luces se quedan encendidas y se apagan al soltarlo.",
    Pulse: "La luz late como un corazón mientras la tecla está pulsada."
  };
  var LIGHT_PARAMS = {
    Normal: [],
    Fading: ["fading_speed"],
    Velocity: ["velocity_speed"],
    Pedal: ["pedal_speed"],
    Pulse: ["pulse_animation_speed", "pulse_animation_distance", "pulse_flicker_strength", "pulse_flicker_speed"]
  };

  // Idle animations: value the server stores → Spanish name.
  var IDLE_ANIMATIONS = [
    { id: "Rainbow", label: "Arcoíris" },
    { id: "Rainbow Cycle", label: "Arcoíris continuo" },
    { id: "Breathing", label: "Respirar" },
    { id: "Theater Chase", label: "Persecución" },
    { id: "Theater Chase Rainbow", label: "Persecución arcoíris" },
    { id: "Fireplace", label: "Chimenea" },
    { id: "Sound of da police", label: "Policía" },
    { id: "Scanner", label: "Escáner" },
    { id: "Wave", label: "Ola" },
    { id: "Lava Lamp", label: "Lámpara de lava" },
    { id: "Aurora", label: "Aurora" },
    { id: "Kaleidoscope", label: "Calidoscopio" },
    { id: "Fireworks", label: "Fuegos artificiales" }
  ];
  var SPEED_PRESETS = [
    { id: "Slow", label: "Lenta" },
    { id: "Medium", label: "Media" },
    { id: "Fast", label: "Rápida" }
  ];
  var DAYS = [  // 0 = Monday … 6 = Sunday, as the server stores them
    { id: 0, short: "L", name: "Lun" }, { id: 1, short: "M", name: "Mar" }, { id: 2, short: "X", name: "Mié" },
    { id: 3, short: "J", name: "Jue" }, { id: 4, short: "V", name: "Vie" }, { id: 5, short: "S", name: "Sáb" },
    { id: 6, short: "D", name: "Dom" }
  ];

  // Colours offered (the backend takes any RGB).
  var PALETTE = [
    { hex: "FFFFFF", name: "Blanco" }, { hex: "FF0000", name: "Rojo" }, { hex: "FF8000", name: "Naranja" },
    { hex: "FFFF00", name: "Amarillo" }, { hex: "80FF00", name: "Lima" }, { hex: "00FF00", name: "Verde" },
    { hex: "00FFFF", name: "Turquesa" }, { hex: "0080FF", name: "Azul claro" }, { hex: "0000FF", name: "Azul" },
    { hex: "8000FF", name: "Violeta" }, { hex: "FF00FF", name: "Magenta" }, { hex: "FF69B4", name: "Rosa" }
  ];

  // Colour settings that are a single "RRGGBB" in /api/get_settings.
  var COLOR_FIELDS = {
    color:      { setting: "led_color",              from: "led_color",              label: "Color" },
    slowest:    { setting: "speed_slowest_color",    from: "speed_slowest_color",    label: "Color al tocar despacio" },
    fastest:    { setting: "speed_fastest_color",    from: "speed_fastest_color",    label: "Color al tocar deprisa" },
    gradStart:  { setting: "gradient_start_color",   from: "gradient_start_color",   label: "Color del principio" },
    gradEnd:    { setting: "gradient_end_color",     from: "gradient_end_color",     label: "Color del final" },
    inScale:    { setting: "key_in_scale_color",     from: "key_in_scale_color",     label: "Color de las teclas de la escala" },
    notInScale: { setting: "key_not_in_scale_color", from: "key_not_in_scale_color", label: "Color de las demás teclas" },
    backlightColor: { setting: "backlight_color", from: "backlight_color", label: "Color de la luz de fondo" },
    sidesColor: { setting: "sides_color",          from: "sides_color",            label: "Color de las luces de los lados" }
  };

  // Numbers. `unit` is how it is shown; `to(v)` makes the value the server wants, `fromRaw(raw)`
  // the reverse. Seconds are stored by the server as milliseconds, flicker as radians per second.
  var TWO_PI = 2 * Math.PI;
  function msToSeconds(raw) { return round(Number(raw) / 1000, 1); }
  function secondsToMs(v) { return Math.round(v * 1000); }
  var FIELDS = {
    rainbow_offset:  { min: -1024, max: 1024, dec: 0, step: 10, big: 100 },
    rainbow_scale:   { min: -1024, max: 1024, dec: 0, step: 10, big: 100 },
    rainbow_timeshift: { min: -1024, max: 1024, dec: 0, step: 10, big: 100 },
    velocityrainbow_offset: { min: -1024, max: 1024, dec: 0, step: 10, big: 100 },
    velocityrainbow_scale:  { min: -1024, max: 1024, dec: 0, step: 10, big: 100 },
    velocityrainbow_curve:  { min: -1024, max: 1024, dec: 0, step: 10, big: 100 },
    speed_max_notes: { min: 1, max: 255, dec: 0, step: 1, big: 10 },
    speed_period_in_seconds: { min: 0.1, max: 255, dec: 1, step: 0.1, big: 1, unit: "s" },
    fading_speed:    { min: 0.1, max: 10, dec: 1, step: 0.1, big: 1, unit: "s", fromRaw: msToSeconds, to: secondsToMs },
    velocity_speed:  { min: 0.5, max: 10, dec: 1, step: 0.5, big: 1, unit: "s", fromRaw: msToSeconds, to: secondsToMs },
    pedal_speed:     { min: 0.5, max: 10, dec: 1, step: 0.5, big: 1, unit: "s", fromRaw: msToSeconds, to: secondsToMs },
    pulse_animation_speed: { min: 0.2, max: 10, dec: 1, step: 0.1, big: 1, unit: "s", fromRaw: msToSeconds, to: secondsToMs },
    pulse_animation_distance: { min: 1, max: 100, dec: 0, step: 1, big: 10 },
    pulse_flicker_strength: { min: 1, max: 100, dec: 0, step: 1, big: 10, unit: "%" },
    pulse_flicker_speed: { min: 0.1, max: 20, dec: 1, step: 0.1, big: 1, unit: "Hz",
      fromRaw: function (raw) { return round(Number(raw) / TWO_PI, 1); },
      to: function (v) { return round(v * TWO_PI, 4); } },
    backlight_brightness: { min: 0, max: 100, dec: 0, step: 5, big: 20, unit: "%" },
    animation_delay: { min: 0, max: 9999, dec: 0, step: 1, big: 10, unit: "min" },
    idle_timeout_minutes: { min: 1, max: 9999, dec: 0, step: 1, big: 10, unit: "min" },
    screensaver_delay: { min: 0, max: 9999, dec: 0, step: 1, big: 10, unit: "min" },
    screen_off_delay: { min: 0, max: 9999, dec: 0, step: 1, big: 10, unit: "min" }
  };
  var DEFAULT_RAW = {
    rainbow_offset: 0, rainbow_scale: 100, rainbow_timeshift: 0,
    velocityrainbow_offset: 210, velocityrainbow_scale: 120, velocityrainbow_curve: 0,
    speed_max_notes: 18, speed_period_in_seconds: 0.8,
    fading_speed: 1000, velocity_speed: 1000, pedal_speed: 1000, pulse_animation_speed: 1000,
    pulse_animation_distance: 10, pulse_flicker_strength: 5, pulse_flicker_speed: 30,
    backlight_brightness: 0, animation_delay: 0, idle_timeout_minutes: 10,
    screensaver_delay: 10, screen_off_delay: 60
  };
  // Name of the field in /api/get_settings (or /api/get_idle_animation_settings) when it differs.
  var RAW_NAME = { fading_speed: "fadingspeed", animation_delay: "led_animation_delay" };

  var NOTE_RANGE = { min: 20, max: 108, big: 12 };
  var NOTE_NAMES = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"];
  var SCALE_KEYS = NOTE_NAMES;

  // ------------------------------------------------------------------ pure helpers
  function clamp(v, min, max) { return Math.max(min, Math.min(max, v)); }
  function round(v, dec) { var f = Math.pow(10, dec || 0); return Math.round(v * f) / f; }
  function stepValue(v, delta, min, max, dec) { return clamp(round(Number(v) + delta, dec), min, max); }

  function formatNumber(v, dec) {
    var n = Number(v);
    if (isNaN(n)) return "–";
    return round(n, dec || 0).toFixed(dec || 0).replace(".", ",");
  }

  function parseNumberInput(text, min, max, dec) {
    var t = String(text == null ? "" : text).trim().replace(",", ".");
    if (!/^-?\d+(\.\d+)?$/.test(t)) return null;
    return clamp(round(parseFloat(t), dec), min, max);
  }

  function toNumber(v, fallback) {
    var n = parseFloat(v);
    return isNaN(n) ? fallback : n;
  }

  function hexOf(color) {
    var h = String(color || "").replace("#", "").toUpperCase();
    return /^[0-9A-F]{6}$/.test(h) ? h : "";
  }

  function rgbHex(rgb) {
    if (!Array.isArray(rgb) || rgb.length < 3) return "";
    var out = "";
    for (var i = 0; i < 3; i++) {
      var n = parseInt(rgb[i], 10);
      if (isNaN(n)) return "";
      out += ("0" + clamp(n, 0, 255).toString(16)).slice(-2);
    }
    return out.toUpperCase();
  }

  /** Readable ink (dark or white) for text over the colour "RRGGBB". */
  function inkFor(hex) {
    var h = hexOf(hex);
    if (!h) return "#ffffff";
    var r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
    return 0.299 * r + 0.587 * g + 0.114 * b > 150 ? "#14182e" : "#ffffff";
  }

  /** MIDI note → «Do4» (60 is Do4). */
  function noteName(n) {
    var i = parseInt(n, 10);
    if (isNaN(i) || i < 0 || i > 127) return "–";
    return NOTE_NAMES[i % 12] + (Math.floor(i / 12) - 1);
  }

  /** «La» + major/minor for scale_key 0-23 (0-11 major, 12-23 minor). */
  function scaleInfo(key) {
    var k = clamp(parseInt(key, 10) || 0, 0, 23);
    return { note: k % 12, minor: k >= 12 };
  }
  function scaleKeyOf(note, minor) { return clamp(parseInt(note, 10) || 0, 0, 11) + (minor ? 12 : 0); }
  function scaleName(key) {
    var s = scaleInfo(key);
    return NOTE_NAMES[s.note] + (s.minor ? " menor" : " mayor");
  }

  /** The gradient bar CSS for a colormap preview (list of [r, g, b], any length); "" when unusable. */
  function colormapCss(lut) {
    if (!Array.isArray(lut) || lut.length < 2) return "";
    var stops = [], n = lut.length;
    var count = Math.min(n, 12);
    for (var i = 0; i < count; i++) {
      var idx = Math.round(i * (n - 1) / (count - 1));
      var hex = rgbHex(lut[idx]);
      if (!hex) return "";
      stops.push("#" + hex + " " + Math.round(i * 100 / (count - 1)) + "%");
    }
    return "linear-gradient(90deg, " + stops.join(", ") + ")";
  }

  /** Mode → ids of the parameter blocks to show. */
  function visibleParams(mode) { return MODE_PARAMS[mode] || []; }
  function lightParams(mode) { return LIGHT_PARAMS[mode] || []; }

  // --- schedule
  function formatTime(minutes) {
    var m = clamp(Math.round(Number(minutes) || 0), 0, 1439);
    return ("0" + Math.floor(m / 60)).slice(-2) + ":" + ("0" + (m % 60)).slice(-2);
  }
  /** "18:30" (or "18.30", "1830", "18") → minutes since midnight, or null. */
  function parseTime(text) {
    var t = String(text == null ? "" : text).trim().replace(/[.,]/g, ":");
    var m = /^(\d{1,2}):(\d{1,2})$/.exec(t) || /^(\d{1,2})(\d{2})$/.exec(t) || /^(\d{1,2})()$/.exec(t);
    if (!m) return null;
    var h = parseInt(m[1], 10), mi = m[2] === "" ? 0 : parseInt(m[2], 10);
    if (h > 23 || mi > 59) return null;
    return h * 60 + mi;
  }
  function clockToMinutes(text) { return parseTime(text); }

  /** "Lun, Mié" (all seven: «Todos los días»; Mon-Fri: «De lunes a viernes»). */
  function daysLabel(days) {
    var set = {};
    (Array.isArray(days) ? days : []).forEach(function (d) { var n = parseInt(d, 10); if (n >= 0 && n <= 6) set[n] = true; });
    var list = DAYS.filter(function (d) { return set[d.id]; });
    if (list.length === 0) return "Ningún día";
    if (list.length === 7) return "Todos los días";
    if (list.length === 5 && !set[5] && !set[6]) return "De lunes a viernes";
    if (list.length === 2 && set[5] && set[6]) return "Fines de semana";
    return list.map(function (d) { return d.name; }).join(", ");
  }
  function scheduleLabel(s) {
    var item = s || {};
    return String(item.startTime || "--:--") + " – " + String(item.endTime || "--:--") + " · " + daysLabel(item.days);
  }
  /** Server list → clean list [{enabled, startTime, endTime, days:[…]}] (garbage dropped). */
  function readSchedule(list) {
    if (!Array.isArray(list)) return [];
    var out = [];
    list.forEach(function (s) {
      if (!s || typeof s !== "object") return;
      var a = parseTime(s.startTime), b = parseTime(s.endTime);
      if (a === null || b === null) return;
      var days = (Array.isArray(s.days) ? s.days : []).map(function (d) { return parseInt(d, 10); })
        .filter(function (d, i, arr) { return d >= 0 && d <= 6 && arr.indexOf(d) === i; }).sort();
      out.push({ enabled: s.enabled !== false, startTime: formatTime(a), endTime: formatTime(b), days: days });
    });
    return out;
  }
  function toggleDay(days, id) {
    var list = (days || []).slice();
    var at = list.indexOf(id);
    if (at >= 0) list.splice(at, 1); else list.push(id);
    return list.sort();
  }

  // --- presets
  /** "Mi_preset.xml" → "Mi_preset". */
  function presetName(file) { return String(file == null ? "" : file).replace(/\.xml$/i, ""); }
  function cleanPresets(list) {
    if (!Array.isArray(list)) return [];
    return list.filter(function (f) { return typeof f === "string" && /\.xml$/i.test(f); });
  }
  /** Typed preset name → clean name or null: no slashes/control characters, 1-40 letters. */
  function validPresetName(text) {
    var t = String(text == null ? "" : text).trim().replace(/\.xml$/i, "");
    if (!t || t.length > 40 || /[\/\\\0<>:"|?*]/.test(t) || t === "." || t === "..") return null;
    return t;
  }

  // --- reading settings
  function parseList(raw) {
    var list = raw;
    if (typeof raw === "string") {
      try { list = JSON.parse(raw); } catch (e) {
        try { list = JSON.parse(raw.replace(/\(/g, "[").replace(/\)/g, "]")); } catch (e2) { return []; }
      }
    }
    return Array.isArray(list) ? list : [];
  }

  function readMulticolor(colors, ranges) {
    var cs = parseList(colors), rs = parseList(ranges), out = [];
    for (var i = 0; i < cs.length; i++) {
      // A corrupt colour keeps its slot (index = position in the server list) so ± edits the zone shown
      var hex = rgbHex(cs[i]) || "FFFFFF";
      var range = Array.isArray(rs[i]) ? rs[i] : [NOTE_RANGE.min, NOTE_RANGE.max];
      out.push({
        index: i, hex: hex,
        left: clamp(parseInt(range[0], 10) || NOTE_RANGE.min, NOTE_RANGE.min, NOTE_RANGE.max),
        right: clamp(parseInt(range[1], 10) || NOTE_RANGE.max, NOTE_RANGE.min, NOTE_RANGE.max)
      });
    }
    return out;
  }

  function fieldValue(key, raw) {
    var f = FIELDS[key];
    var n = toNumber(raw, NaN);
    if (isNaN(n)) n = DEFAULT_RAW[key];
    var v = f.fromRaw ? f.fromRaw(n) : n;
    return clamp(round(v, f.dec), f.min, f.max);
  }
  function fieldOut(key, v) { var f = FIELDS[key]; return f.to ? f.to(v) : v; }

  var COLORMAP_FIELDS = { rainbow_colormap: "Rainbow", velocityrainbow_colormap: "Rainbow-FastLED" };

  /** Map /api/get_settings (+ idle settings) to the page state (every value validated). */
  function readSettings(d, idle) {
    d = d || {};
    idle = idle || {};
    var modes = COLOR_MODES.map(function (m) { return m.id; });
    var lmodes = LIGHT_MODES.map(function (m) { return m.id; });
    var v = {
      colorMode: modes.indexOf(d.color_mode) >= 0 ? d.color_mode : "Single",
      lightMode: lmodes.indexOf(d.light_mode) >= 0 ? d.light_mode : "Normal",
      multicolor: readMulticolor(d.multicolor, d.multicolor_range),
      iteration: String(d.multicolor_iteration) === "1" || d.multicolor_iteration === true,
      scaleKey: clamp(parseInt(d.scale_key, 10) || 0, 0, 23),
      sidesMode: ["Off", "Main", "RGB"].indexOf(d.sides_color_mode) >= 0 ? d.sides_color_mode : "Off",
      idleOff: String(d.disable_backlight_on_idle) === "1" || d.disable_backlight_on_idle === true,
      idleType: "Rainbow", animSpeed: "Medium", animSpeedMs: null, schedule: []
    };
    Object.keys(COLOR_FIELDS).forEach(function (k) { v[k] = hexOf(d[COLOR_FIELDS[k].from]) || "FFFFFF"; });
    Object.keys(COLORMAP_FIELDS).forEach(function (k) {
      v[k] = typeof d[k] === "string" && d[k] ? d[k] : COLORMAP_FIELDS[k];
    });
    Object.keys(FIELDS).forEach(function (k) {
      var raw = d[RAW_NAME[k] || k];
      if (raw === undefined) raw = idle[RAW_NAME[k] || k];
      v[k] = fieldValue(k, raw);
    });
    var type = idle.led_animation;
    if (IDLE_ANIMATIONS.some(function (a) { return a.id === type; })) v.idleType = type;
    var sp = idle.led_animation_speed;
    if (SPEED_PRESETS.some(function (p) { return p.id === sp; })) v.animSpeed = sp;
    else if (sp !== undefined && sp !== "" && !isNaN(parseInt(sp, 10))) { v.animSpeed = "custom"; v.animSpeedMs = parseInt(sp, 10); }
    v.schedule = readSchedule(idle.idle_animation_schedule);
    return v;
  }

  function speedLabel(v) {
    if (v.animSpeed === "custom") return "Personalizada (" + v.animSpeedMs + " ms)";
    var p = SPEED_PRESETS.filter(function (s) { return s.id === v.animSpeed; })[0];
    return p ? p.label : "Media";
  }

  var helpers = {
    COLOR_MODES: COLOR_MODES, MODE_TEXT: MODE_TEXT, MODE_PARAMS: MODE_PARAMS, LIGHT_MODES: LIGHT_MODES,
    LIGHT_TEXT: LIGHT_TEXT, LIGHT_PARAMS: LIGHT_PARAMS, IDLE_ANIMATIONS: IDLE_ANIMATIONS, SPEED_PRESETS: SPEED_PRESETS,
    DAYS: DAYS, PALETTE: PALETTE, COLOR_FIELDS: COLOR_FIELDS, FIELDS: FIELDS, NOTE_RANGE: NOTE_RANGE,
    NOTE_NAMES: NOTE_NAMES, SCALE_KEYS: SCALE_KEYS,
    clamp: clamp, stepValue: stepValue, formatNumber: formatNumber, parseNumberInput: parseNumberInput,
    hexOf: hexOf, rgbHex: rgbHex, inkFor: inkFor, noteName: noteName, scaleInfo: scaleInfo, scaleKeyOf: scaleKeyOf,
    scaleName: scaleName, colormapCss: colormapCss, visibleParams: visibleParams, lightParams: lightParams,
    formatTime: formatTime, parseTime: parseTime, clockToMinutes: clockToMinutes, daysLabel: daysLabel,
    scheduleLabel: scheduleLabel, readSchedule: readSchedule, toggleDay: toggleDay, presetName: presetName,
    cleanPresets: cleanPresets, validPresetName: validPresetName, readMulticolor: readMulticolor,
    fieldValue: fieldValue, fieldOut: fieldOut, readSettings: readSettings, speedLabel: speedLabel
  };
  root.PLVLucesMas = helpers;
  if (typeof module !== "undefined") module.exports = helpers;

  // ------------------------------------------------------------------ component
  function adminLucesMas() {
    var T = root.Touch;
    return {
      ready: false,
      tab: "color",
      F: FIELDS,
      palette: PALETTE,
      modes: COLOR_MODES, lightModes: LIGHT_MODES, idleAnimations: IDLE_ANIMATIONS, speedPresets: SPEED_PRESETS,
      days: DAYS, noteNames: NOTE_NAMES, range: NOTE_RANGE,
      v: readSettings({}, {}),
      maps: [],              // [{name, css}] from /api/get_colormap_gradients
      picker: { open: false, key: null, title: "", index: -1 },
      presets: [], presetsLoaded: false, selected: null,
      draft: { start: 18 * 60, end: 20 * 60, days: [] },
      _q: Promise.resolve(),
      _sent: {},

      init: function () { T.adminPageInit(this, this.load); },

      // ------------------------------------------------------------ loading
      load: function () {
        var self = this;
        return Promise.all([T.api("/api/get_settings"), T.api("/api/get_idle_animation_settings"),
                            T.api("/api/get_colormap_gradients")]).then(function (r) {
          var s = r[0], idle = r[1], maps = r[2];
          if (!s.ok) { T.toast(T.errorText(s.data.error)); return; }
          self.v = readSettings(s.data, idle.ok ? idle.data : {});
          self._sent = {};
          if (maps.ok) {
            self.maps = Object.keys(maps.data || {}).map(function (name) {
              return { name: name, css: colormapCss(maps.data[name]) };
            });
          }
          if (!idle.ok) T.toast("No se han podido leer las animaciones");
        });
      },
      loadPresets: function () {
        var self = this;
        return T.api("/api/presets").then(function (res) {
          self.presetsLoaded = true;
          if (!res.ok || res.data.success === false) { T.toast(T.errorText(res.ok ? "" : res.data.error)); return; }
          self.presets = cleanPresets(res.data.presets);
          if (self.presets.indexOf(self.selected) < 0) self.selected = null;
        });
      },
      setTab: function (name) {
        this.tab = name;
        if (name === "presets") this.loadPresets();
      },

      // ------------------------------------------------------------ sending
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
      queue: function (fn) {
        this._q = this._q.then(fn, fn);
        return this._q;
      },
      /** A change that failed (send already toasted): show the value the piano really has. */
      failed: function () { return this.load(); },

      // ------------------------------------------------------------ choices
      showParam: function (id) { return visibleParams(this.v.colorMode).indexOf(id) >= 0; },
      setSides: function (id) { this.choose("sidesMode", "sides_color_mode", id); },
      setIdleOff: function (on) {
        var self = this;
        if (this.v.idleOff === on) return;
        this.v.idleOff = on;
        this.queue(function () { return self.setting("disable_backlight_on_idle", on ? "true" : "false"); })
          .then(function (ok) { if (!ok) self.failed(); });
      },
      showLight: function (id) { return lightParams(this.v.lightMode).indexOf(id) >= 0; },
      modeText: function () { return MODE_TEXT[this.v.colorMode]; },
      lightText: function () { return LIGHT_TEXT[this.v.lightMode]; },
      choose: function (key, setting, value) {
        var self = this;
        if (this.v[key] === value) return;
        var before = this.v[key];
        this.v[key] = value;
        this.queue(function () { return self.setting(setting, value); }).then(function (ok) {
          if (!ok) { self.v[key] = before; self.failed(); }
        });
      },
      setMode: function (id) { this.choose("colorMode", "color_mode", id); },
      setLight: function (id) { this.choose("lightMode", "light_mode", id); },
      setMap: function (key, name) { this.choose(key, key, name); },
      mapCss: function (m) { return m.css ? "background: " + m.css : ""; },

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
          submit: function (text) { return parseNumberInput(text, f.min, f.max, f.dec) === null ? "Escribe un número" : null; }
        }).then(function (text) {
          if (text === null) return;
          self.setNum(key, parseNumberInput(text, f.min, f.max, f.dec));
        });
      },
      setNum: function (key, next) {
        var self = this;
        if (next === null || next === this.v[key]) return;
        this.v[key] = next;
        this.queue(function () {
          var value = self.v[key];
          if (self._sent[key] === value) return true;
          return self.setting(key, fieldOut(key, value)).then(function (ok) {
            if (ok) self._sent[key] = value; else self.failed();
            return ok;
          });
        });
      },

      // ------------------------------------------------------------ colours
      /** Open the colour list for a single colour setting (key of COLOR_FIELDS) or a multicolor item. */
      openPicker: function (key, index) {
        var title = key === "multi" ? "Color de la zona " + (index + 1) : COLOR_FIELDS[key].label;
        this.picker = { open: true, key: key, title: title, index: index === undefined ? -1 : index };
      },
      closePicker: function () { this.picker.open = false; },
      currentHex: function () {
        var p = this.picker;
        if (!p.open) return "";
        return p.key === "multi" ? (this.v.multicolor[p.index] || {}).hex : this.v[p.key];
      },
      pickColor: function (c) {
        var self = this, p = this.picker;
        this.picker.open = false;
        if (p.key === "multi") {
          var item = this.v.multicolor[p.index];
          if (!item || item.hex === c.hex) return;
          item.hex = c.hex;
          this.queue(function () { return self.setting("multicolor", c.hex, p.index); })
            .then(function (ok) { if (!ok) self.failed(); });
          return;
        }
        if (this.v[p.key] === c.hex) return;
        var before = this.v[p.key];
        this.v[p.key] = c.hex;
        this.queue(function () { return self.setting(COLOR_FIELDS[p.key].setting, c.hex); }).then(function (ok) {
          if (!ok) { self.v[p.key] = before; self.failed(); }
        });
      },
      chip: function (hex) { return "background-color: #" + (hexOf(hex) || "FFFFFF"); },
      ink: inkFor,

      // ------------------------------------------------------------ multicolor
      noteName: noteName,
      bumpRange: function (i, side, delta) {
        var item = this.v.multicolor[i];
        if (!item) return;
        var lo = side === "left" ? NOTE_RANGE.min : item.left, hi = side === "left" ? item.right : NOTE_RANGE.max;
        this.writeRange(i, side, stepValue(item[side], delta, lo, hi, 0));
      },
      writeRange: function (i, side, note) {
        var self = this, item = this.v.multicolor[i];
        if (!item || item[side] === note) return;
        item[side] = note;
        this.queue(function () {
          var it = self.v.multicolor[i];
          return it ? self.setting("multicolor_range_" + side, it[side], i) : true;
        }).then(function (ok) { if (!ok) self.failed(); });
      },
      addZone: function () {
        var self = this;
        this.queue(function () { return self.setting("add_multicolor", 0); })
          .then(function (ok) { return ok ? self.load() : null; });
      },
      removeZone: function (i) {
        var self = this;
        T.confirmAsk({ title: "¿Quitar este color?", text: "Esa zona del teclado dejará de tener su color.", okLabel: "Quitar", danger: true })
          .then(function (yes) {
            if (!yes) return;
            return self.queue(function () { return self.setting("remove_multicolor", i); })
              .then(function (ok) { return self.load(); });
          });
      },
      setIteration: function (on) {
        var self = this;
        if (this.v.iteration === on) return;
        this.v.iteration = on;
        this.queue(function () { return self.setting("multicolor_iteration", on ? "true" : "false"); })
          .then(function (ok) { if (!ok) self.failed(); });
      },

      // ------------------------------------------------------------ scale
      scaleNote: function () { return scaleInfo(this.v.scaleKey).note; },
      scaleMinor: function () { return scaleInfo(this.v.scaleKey).minor; },
      setScale: function (note, minor) {
        var self = this, key = scaleKeyOf(note, minor);
        if (key === this.v.scaleKey) return;
        var before = this.v.scaleKey;
        this.v.scaleKey = key;
        this.queue(function () { return self.setting("scale_key", key); }).then(function (ok) {
          if (!ok) { self.v.scaleKey = before; self.failed(); }
        });
      },

      // ------------------------------------------------------------ animations
      setIdleType: function (id) { this.choose("idleType", "led_animation", id); },
      setSpeed: function (id) {
        var self = this;
        if (this.v.animSpeed === id) return;
        this.v.animSpeed = id;
        this.queue(function () { return self.send("/api/change_animation_speed?speed_value=" + encodeURIComponent(id)); })
          .then(function (ok) { if (!ok) self.failed(); });
      },
      customSpeed: function () {
        var self = this;
        T.requestText({
          title: "Velocidad en milisegundos (entre 1 y 1000)", symbols: true, max: 4, value: "",
          submit: function (text) { return parseNumberInput(text, 1, 1000, 0) === null ? "Escribe un número" : null; }
        }).then(function (text) {
          if (text === null) return;
          var ms = parseNumberInput(text, 1, 1000, 0);
          self.v.animSpeed = "custom";
          self.v.animSpeedMs = ms;
          self.queue(function () { return self.send("/api/change_animation_speed?speed_value=" + ms); })
            .then(function (ok) { if (!ok) self.failed(); });
        });
      },
      speedText: function () { return speedLabel(this.v); },

      // ------------------------------------------------------------ schedule
      formatTime: formatTime,
      daysLabel: daysLabel,
      scheduleLabel: scheduleLabel,
      bumpDraft: function (which, delta) {
        this.draft[which] = clamp(this.draft[which] + delta, 0, 1439);
      },
      typeDraft: function (which, label) {
        var self = this;
        T.requestText({
          title: label + " (por ejemplo 18:30)", symbols: true, max: 5, value: "",
          submit: function (text) { return parseTime(text) === null ? "Escribe la hora así: 18:30" : null; }
        }).then(function (text) {
          if (text === null) return;
          self.draft[which] = parseTime(text);
        });
      },
      toggleDraftDay: function (id) { this.draft.days = toggleDay(this.draft.days, id); },
      hasDay: function (id) { return this.draft.days.indexOf(id) >= 0; },
      saveSchedule: function (list) {
        var self = this;
        return this.queue(function () {
          return T.adminCall("/api/save_idle_animation_schedule", { schedule: list }).then(function (res) {
            if (res.ok && res.data.success !== false) return true;
            if (!res.ok && res.data.error === "cancelled") return false;
            T.toast(res.ok ? "Ese horario se pisa con otro o no vale" : T.errorText(res.data.error));
            return false;
          });
        }).then(function (ok) {
          if (ok) self.v.schedule = list; else self.failed();
          return ok;
        });
      },
      addSchedule: function () {
        var d = this.draft, self = this;
        if (d.days.length === 0) { T.toast("Elige al menos un día"); return; }
        if (d.start === d.end) { T.toast("La hora de inicio y la de fin no pueden ser la misma"); return; }
        var item = { enabled: true, startTime: formatTime(d.start), endTime: formatTime(d.end), days: d.days.slice() };
        this.saveSchedule(this.v.schedule.concat([item])).then(function (ok) {
          if (ok) self.draft.days = [];
        });
      },
      removeSchedule: function (i) {
        this.saveSchedule(this.v.schedule.filter(function (_, k) { return k !== i; }));
      },
      toggleSchedule: function (i) {
        this.saveSchedule(this.v.schedule.map(function (s, k) {
          return k === i ? { enabled: !s.enabled, startTime: s.startTime, endTime: s.endTime, days: s.days } : s;
        }));
      },

      // ------------------------------------------------------------ presets
      presetLabel: presetName,
      selectPreset: function (file) { this.selected = this.selected === file ? null : file; },
      /** POST a guarded preset endpoint; true on success (PIN cancelled: silent). */
      presetCall: function (path, body) {
        return T.adminCall(path, body).then(function (res) {
          if (res.ok && res.data.success !== false) return true;
          if (!res.ok && res.data.error === "cancelled") return false;
          T.toast(res.ok ? "No se ha podido: " + String(res.data.error || "error") : T.errorText(res.data.error));
          return false;
        });
      },
      loadPreset: function () {
        var self = this, file = this.selected;
        if (!file) return;
        T.confirmAsk({
          title: "¿Cargar «" + presetName(file) + "»?",
          text: "Las luces cambian a esa configuración. La actual se pierde si no la has guardado.", okLabel: "Cargar"
        }).then(function (yes) {
          if (!yes) return;
          return self.presetCall("/api/presets/load", { name: file }).then(function (ok) {
            if (ok) { T.toast("Preset cargado"); return self.load(); }
          });
        });
      },
      overwritePreset: function () {
        var self = this, file = this.selected;
        if (!file) return;
        T.confirmAsk({
          title: "¿Guardar encima de «" + presetName(file) + "»?",
          text: "Se sustituye lo que tenía por las luces de ahora.", okLabel: "Guardar", danger: true
        }).then(function (yes) {
          if (!yes) return;
          return self.presetCall("/api/presets", { name: file }).then(function (ok) {
            if (ok) T.toast("Preset guardado");
          });
        });
      },
      saveAs: function () {
        var self = this;
        T.requestText({
          title: "Nombre del preset nuevo", max: 40,
          submit: function (text) {
            var name = validPresetName(text);
            if (!name) return "Ese nombre no vale";
            if (self.presets.indexOf(name + ".xml") >= 0) return "Ya hay uno con ese nombre";
            return self.presetCall("/api/presets", { name: name }).then(function (ok) { return ok ? null : "No se ha podido guardar"; });
          }
        }).then(function (text) {
          if (text === null) return;
          var name = validPresetName(text) + ".xml";
          T.toast("Preset guardado");
          return self.loadPresets().then(function () { self.selected = name; });
        });
      },
      renamePreset: function () {
        var self = this, file = this.selected;
        if (!file) return;
        T.requestText({
          title: "Nuevo nombre para «" + presetName(file) + "»", max: 40, value: presetName(file),
          submit: function (text) {
            var name = validPresetName(text);
            if (!name) return "Ese nombre no vale";
            if (name + ".xml" === file) return null;
            if (self.presets.indexOf(name + ".xml") >= 0) return "Ya hay uno con ese nombre";
            return self.presetCall("/api/presets/rename", { old_name: file, new_name: name + ".xml" })
              .then(function (ok) { return ok ? null : "No se ha podido cambiar"; });
          }
        }).then(function (text) {
          if (text === null) return;
          var name = validPresetName(text) + ".xml";
          return self.loadPresets().then(function () { self.selected = self.presets.indexOf(name) >= 0 ? name : null; });
        });
      },
      deletePreset: function () {
        var self = this, file = this.selected;
        if (!file) return;
        T.confirmAsk({
          title: "¿Borrar «" + presetName(file) + "»?", text: "No se puede deshacer.", okLabel: "Borrar", danger: true
        }).then(function (yes) {
          if (!yes) return;
          return self.presetCall("/api/presets/delete", { name: file }).then(function (ok) {
            if (ok) { self.selected = null; return self.loadPresets(); }
          });
        });
      }
    };
  }

  root.adminLucesMas = adminLucesMas;
})(typeof window !== "undefined" ? window : globalThis);
