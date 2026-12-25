/* Admin «Sistema» extras (/touch/admin/sistema): tabs Estado · Registros · Ajustes next to the
   existing «Acciones» (update / restart / shut down), which live in adminSystem() in touch.js.
   Pure helpers first (tests/js/admin_system.test.mjs), then adminSystemFull(), which wraps adminSystem(). */
(function (root) {
  "use strict";

  var STATUS_MS = 3000;            // «Estado» refresh while the tab is visible
  var LOG_CHOICES = [50, 100, 300];
  var TZ_SHOWN = 60;               // longest timezone list drawn at once
  var LCD_TYPES = [{ id: "1in44", label: "1,44 pulgadas" }, { id: "1in3", label: "1,3 pulgadas" }];

  function num(v) { var n = Number(v); return isFinite(n) ? n : null; }

  /** 1536 → «1,5 KB»; Spanish decimal comma, one decimal below 10, none from 10 up. */
  function formatBytes(n) {
    var v = num(n);
    if (v === null || v < 0) return "—";
    var units = ["B", "KB", "MB", "GB", "TB"], i = 0;
    while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
    var txt = i === 0 || v >= 10 ? String(Math.round(v)) : (Math.round(v * 10) / 10).toFixed(1).replace(".", ",");
    return txt + " " + units[i];
  }

  /** Any number → whole percent 0-100 (bad values count as 0). */
  function percent(v) {
    var p = num(v);
    return p === null ? 0 : Math.max(0, Math.min(100, Math.round(p)));
  }

  function pctText(v) { return percent(v) + " %"; }

  /** /api/get_homepage_data → the five cards of «Estado»; null when the answer is not usable. */
  function readStats(d) {
    if (!d || typeof d !== "object" || num(d.cpu_usage) === null) return null;
    var temp = num(d.cpu_temp), freq = num(d.cpu_freq), cores = num(d.cpu_count);
    var cpuSub = [];
    if (temp !== null && temp > 0) cpuSub.push(String(Math.round(temp)).replace(".", ",") + " °C");
    if (freq !== null && freq > 0) cpuSub.push(Math.round(freq) + " MHz");
    if (cores !== null && cores > 0) cpuSub.push(cores + (cores === 1 ? " núcleo" : " núcleos"));
    return [
      { key: "cpu", label: "Procesador", big: pctText(d.cpu_usage), pct: percent(d.cpu_usage), sub: cpuSub.join(" · ") },
      { key: "ram", label: "Memoria", big: pctText(d.memory_usage_percent), pct: percent(d.memory_usage_percent),
        sub: formatBytes(d.memory_usage_used) + " de " + formatBytes(d.memory_usage_total) },
      { key: "disk", label: "Tarjeta del equipo", big: pctText(d.card_space_percent), pct: percent(d.card_space_percent),
        sub: formatBytes(d.card_space_used) + " de " + formatBytes(d.card_space_total) },
      { key: "net", label: "Red desde el arranque", big: "↓ " + formatBytes(d.download), pct: -1, sub: "↑ " + formatBytes(d.upload) + " enviados" },
      { key: "proc", label: "Este programa", big: pctText(d.cpu_pid), pct: percent(d.cpu_pid), sub: formatBytes(d.memory_pid) + " de memoria" }
    ];
  }

  /** Lower case, no accents; «_», «/» and «-» count as spaces: «New_York» matches «new york». */
  function normalize(text) {
    var t = String(text == null ? "" : text).toLowerCase();
    if (t.normalize) t = t.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    return t.replace(/[_\/\-]+/g, " ").replace(/\s+/g, " ").trim();
  }

  /** Timezones that contain every word of `query` (no query → all); {items: first `limit`, total}. */
  function filterTimezones(list, query, limit) {
    var names = (Array.isArray(list) ? list : []).filter(function (z) { return typeof z === "string" && z; });
    var words = normalize(query).split(" ").filter(Boolean);
    var hits = names.filter(function (z) {
      var n = normalize(z);
      return words.every(function (w) { return n.indexOf(w) >= 0; });
    });
    var max = limit > 0 ? limit : TZ_SHOWN;
    return { items: hits.slice(0, max), total: hits.length };
  }

  /** «America/New_York» → «America / New York», for reading. */
  function tzLabel(name) { return String(name == null ? "" : name).replace(/_/g, " ").replace(/\//g, " / "); }

  /** Log text from the server → lines without CR or empty edges. */
  function cleanLog(text) {
    if (typeof text !== "string") return "";
    return text.replace(/\r/g, "").replace(/^\n+/, "").replace(/\s+$/, "");
  }

  function lcdLabel(id) {
    for (var i = 0; i < LCD_TYPES.length; i++) if (LCD_TYPES[i].id === id) return LCD_TYPES[i].label;
    return "";
  }

  /** screen_on arrives as bool, 0/1 or "0"/"1". */
  function screenIsOn(v) { return !(v === false || v === 0 || v === "0" || v === "false" || v == null); }

  var helpers = {
    STATUS_MS: STATUS_MS, LOG_CHOICES: LOG_CHOICES, TZ_SHOWN: TZ_SHOWN, LCD_TYPES: LCD_TYPES,
    formatBytes: formatBytes, percent: percent, readStats: readStats, normalize: normalize,
    filterTimezones: filterTimezones, tzLabel: tzLabel, cleanLog: cleanLog, lcdLabel: lcdLabel, screenIsOn: screenIsOn
  };
  root.PLVSystem = helpers;
  if (typeof module !== "undefined") module.exports = helpers;

  // ------------------------------------------------------------------ component
  function adminSystemFull() {
    var T = root.Touch;
    var base = root.adminSystem();

    /** Failed call that is not «no PIN» and not a network drop: this equipment cannot do it (PlatformNull). */
    function unsupported(res) {
      return !res.ok && res.status !== 0 && res.data.error !== "cancelled" && res.data.error !== "admin_required";
    }

    var extra = {
      tab: "acciones",
      cards: [],
      statusOff: false,
      statusLoaded: false,
      logLines: 100,
      logText: "",
      logLoaded: false,
      logOff: false,
      logBusy: false,
      timezone: "",
      timezones: [],
      tzOpen: false,
      tzQuery: "",
      screenOn: true,
      lcd: "",
      lcdTypes: LCD_TYPES,
      logChoices: LOG_CHOICES,
      _statusTimer: null,
      _statusBusy: false,

      init: function () {
        var self = this;
        T.adminPageInit(this, function () { this.loadUpdate(); });
        document.addEventListener("visibilitychange", function () { self.syncStatusTimer(); });
      },

      // ------------------------------------------------------------ tabs
      setTab: function (name) {
        this.tab = name;
        if (name !== "ajustes") this.tzOpen = false;
        this.syncStatusTimer();
        if (name === "estado") this.loadStatus();
        else if (name === "registros" && !this.logLoaded) this.loadLogs();
        else if (name === "ajustes") this.loadSettings();
      },
      tabOn: function (name) { return this.tab === name; },

      // ------------------------------------------------------------ Estado
      syncStatusTimer: function () {
        var self = this;
        var want = this.tab === "estado" && document.visibilityState !== "hidden";
        if (!want && this._statusTimer) { clearInterval(this._statusTimer); this._statusTimer = null; }
        if (want && !this._statusTimer) {
          this._statusTimer = setInterval(function () { self.loadStatus(); }, STATUS_MS);
        }
      },
      loadStatus: function () {
        var self = this;
        if (this._statusBusy) return Promise.resolve();
        this._statusBusy = true;
        return T.api("/api/get_homepage_data").then(function (res) {
          self._statusBusy = false;
          var cards = res.ok ? readStats(res.data) : null;
          if (cards) { self.cards = cards; self.statusOff = false; }
          else if (res.status !== 0) { self.statusOff = true; }
          self.statusLoaded = true;
          return res;
        });
      },

      // ------------------------------------------------------------ Registros
      setLines: function (n) { this.logLines = n; this.loadLogs(); },
      loadLogs: function () {
        var self = this;
        if (this.logBusy) return Promise.resolve();
        this.logBusy = true;
        return T.adminText("/api/get_logs?last_logs=" + encodeURIComponent(this.logLines)).then(function (res) {
          self.logBusy = false;
          if (res.ok && typeof res.data.text === "string") {
            self.logText = cleanLog(res.data.text); self.logOff = false; self.logLoaded = true;
            self.$nextTick(function () { if (self.$refs.log) self.$refs.log.scrollTop = self.$refs.log.scrollHeight; });
          } else if (unsupported(res)) {
            self.logOff = true; self.logLoaded = true;
          } else if (res.data.error !== "cancelled") {
            T.toast(T.errorText(res.data.error));
          }
        });
      },
      logShown: function () { return this.logText || "El registro está vacío."; },

      // ------------------------------------------------------------ Ajustes
      loadSettings: function () {
        var self = this;
        this.loadStatus().then(function (res) {
          var d = res && res.ok ? res.data : null;
          if (!d || typeof d !== "object") return;
          if (typeof d.timezone === "string") self.timezone = d.timezone;
          if (typeof d.display_type === "string") self.lcd = d.display_type;
          self.screenOn = screenIsOn(d.screen_on);
        });
        if (!this.timezones.length) {
          T.api("/api/get_timezones").then(function (res) {
            if (res.ok && Array.isArray(res.data.timezones)) self.timezones = res.data.timezones;
          });
        }
      },
      change: function (name, value) {
        return T.adminGet("/api/change_setting?setting_name=" + encodeURIComponent(name) + "&value=" + encodeURIComponent(value));
      },
      failText: function (res) {
        return unsupported(res) || (res.ok && res.data.success === false) ? "No disponible en este equipo" : T.errorText(res.data.error);
      },

      // -- timezone
      tzShown: function () { return filterTimezones(this.timezones, this.tzQuery, TZ_SHOWN); },
      tzMore: function () { var s = this.tzShown(); return Math.max(0, s.total - s.items.length); },
      tzLabel: tzLabel,
      openTz: function () {
        if (!this.timezones.length) { T.toast("No disponible en este equipo"); return; }
        this.tzQuery = ""; this.tzOpen = true;
      },
      searchTz: function () {
        var self = this;
        T.requestText({ title: "Buscar zona (ciudad o país)", allowEmpty: true, max: 40, value: this.tzQuery })
          .then(function (t) { if (t !== null) self.tzQuery = t; });
      },
      pickTz: function (name) {
        var self = this;
        if (name === this.timezone) { this.tzOpen = false; return; }
        this.change("timezone", name).then(function (res) {
          if (res.ok && res.data.success !== false) {
            self.timezone = name; self.tzOpen = false;
            T.toast("Zona horaria cambiada");
          } else if (res.data.error !== "cancelled") {
            T.toast(self.failText(res));
          }
          self.loadSettings();
        });
      },

      // -- LCD
      setScreen: function (on) {
        var self = this;
        if (on === this.screenOn) return;
        this.change("screen_on", on ? "1" : "0").then(function (res) {
          if (res.ok && res.data.success !== false) self.screenOn = on;
          else if (res.data.error !== "cancelled") T.toast(self.failText(res));
          self.loadSettings();
        });
      },
      setLcd: function (id) {
        var self = this;
        if (id === this.lcd) return;
        T.confirmAsk({
          title: "¿Cambiar el tipo de pantalla?",
          text: "Pon la medida que lleva la pantallita del equipo. Si no coincide, se verá mal. El programa se reinicia solo y tarda menos de un minuto.",
          okLabel: "Cambiar"
        }).then(function (yes) {
          if (!yes) return null;
          return self.change("display_type", id).then(function (res) {
            if (res.ok && res.data.success !== false) {
              self.lcd = id;
              T.toast("Pantalla cambiada. Reiniciando el programa…");
              setTimeout(function () { self.loadSettings(); }, 8000);
            } else if (res.data.error !== "cancelled") {
              T.toast(self.failText(res));
              self.loadSettings();
            }
          });
        });
      },

      // -- factory reset
      factoryReset: function () {
        var self = this;
        T.confirmAsk({
          title: "¿Volver a los ajustes de fábrica?",
          text: "Se pierden todos los ajustes guardados: colores y modos de luces, tamaño y forma de la tira LED, " +
            "puertos y opciones MIDI, tipo de pantalla LCD y la clave guardada del punto de acceso (la clave real del punto de acceso no cambia). " +
            "Las canciones, los usuarios, el PIN de adulto y las redes Wi-Fi no se tocan. No se puede deshacer.",
          okLabel: "Volver a fábrica", danger: true
        }).then(function (yes) {
          if (!yes) return null;
          return self.change("reset_to_default", "0").then(function (res) {
            if (res.ok && res.data.success !== false) T.toast("Ajustes de fábrica restaurados");
            else if (res.data.error !== "cancelled") T.toast(self.failText(res));
            self.loadSettings();
          });
        });
      },

      // -- old web
      openOldWeb: function () { root.location.href = "/?antigua"; }
    };

    // The base init (update row only) is replaced; everything else of adminSystem() stays as it is.
    return Object.assign(base, extra);
  }

  if (typeof window !== "undefined") window.adminSystemFull = adminSystemFull;
})(typeof window !== "undefined" ? window : globalThis);
