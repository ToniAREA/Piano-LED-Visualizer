/* Admin «Red» page (/touch/admin/red). Pure helpers first (tests/js/admin_red.test.mjs), then the
   Alpine component adminRed(), which needs window.Touch from touch.js.
   Tabs: Wi-Fi (connect / disconnect) · Nombre y punto de acceso (local name, hotspot password). */
(function (root) {
  "use strict";

  var HOTSPOT_NAME = "PianoLEDVisualizer";   // fixed by lib/platform.py (the «Hotspot» profile)
  var WIFI_MIN = 8, WIFI_MAX = 63;           // WPA passphrase length
  var HOST_MAX = 63;                         // one DNS label

  /** Signal strength in percent (0-100, as the backend computes it) → 0..4 bars. */
  function signalBars(pct) {
    var p = pct === null || pct === "" ? NaN : Number(pct);
    if (!isFinite(p)) return 0;
    if (p >= 80) return 4;
    if (p >= 60) return 3;
    if (p >= 35) return 2;
    return 1;
  }

  function percent(v) {
    var p = Number(v);
    if (!isFinite(p)) return 0;
    return Math.max(0, Math.min(100, Math.round(p)));
  }

  /** /api/get_wifi_list → [{name, pct, bars}]: no hidden (empty) names, one entry per name (the strongest), strongest first. */
  function cleanNetworks(list) {
    var best = {};
    (Array.isArray(list) ? list : []).forEach(function (n) {
      if (!n || typeof n.ESSID !== "string" || !n.ESSID) return;
      var pct = percent(n["Signal Strength"]);
      if (!Object.prototype.hasOwnProperty.call(best, n.ESSID) || pct > best[n.ESSID].pct) {
        best[n.ESSID] = { name: n.ESSID, pct: pct, bars: signalBars(pct) };
      }
    });
    return Object.keys(best).map(function (k) { return best[k]; }).sort(function (a, b) { return b.pct - a.pct; });
  }

  /** The connection status the backend sends: {connected_wifi, connected_wifi_address}. */
  function readConnection(d) {
    d = d || {};
    var name = typeof d.connected_wifi === "string" ? d.connected_wifi : "";
    var address = typeof d.connected_wifi_address === "string" ? d.connected_wifi_address : "";
    if (name === "Running as hotspot") return { state: "hotspot", name: HOTSPOT_NAME };
    if (name === "Connected" && !address) return { state: "wired", name: "" };
    if (address && name) return { state: "wifi", name: name };
    return { state: "none", name: "" };
  }

  /** «pianoled.local» → «pianoled». */
  function hostName(addr) {
    var t = String(addr == null ? "" : addr).trim();
    return /\.local$/i.test(t) ? t.slice(0, -6) : t;
  }

  /** Error text for a bad local name, null when it is fine (the backend takes letters, digits and hyphens). */
  function validateHostName(text) {
    var t = String(text == null ? "" : text);
    if (!t) return "Escribe un nombre";
    if (t.length > HOST_MAX) return "Como mucho " + HOST_MAX + " letras";
    if (!/^[A-Za-z0-9-]+$/.test(t)) return "Solo letras sin tilde, números y guiones";
    if (t.charAt(0) === "-" || t.charAt(t.length - 1) === "-") return "No puede empezar ni acabar con guion";
    return null;
  }

  function lengthRule(t) {
    return t.length < WIFI_MIN || t.length > WIFI_MAX ? "Tiene que tener de " + WIFI_MIN + " a " + WIFI_MAX + " letras o números" : null;
  }

  /** Wi-Fi password: empty is allowed (open network), otherwise 8-63. */
  function validateWifiPassword(text) {
    var t = String(text == null ? "" : text);
    return t === "" ? null : lengthRule(t);
  }

  /** Hotspot password: at least 8 (the backend), at most 63 (WPA). */
  function validateHotspotPassword(text) {
    var t = String(text == null ? "" : text);
    return lengthRule(t);
  }

  /** A name short enough for the keyboard title. */
  function shortName(name, max) {
    var t = String(name == null ? "" : name), m = max || 20;
    return t.length > m ? t.slice(0, m - 1) + "…" : t;
  }

  var helpers = {
    HOTSPOT_NAME: HOTSPOT_NAME, WIFI_MIN: WIFI_MIN, WIFI_MAX: WIFI_MAX, HOST_MAX: HOST_MAX,
    signalBars: signalBars, cleanNetworks: cleanNetworks, readConnection: readConnection, hostName: hostName,
    validateHostName: validateHostName, validateWifiPassword: validateWifiPassword,
    validateHotspotPassword: validateHotspotPassword, shortName: shortName
  };
  root.PLVRed = helpers;
  if (typeof module !== "undefined") module.exports = helpers;

  // ------------------------------------------------------------------ component
  function adminRed() {
    var T = root.Touch;

    /** Failed GET/POST that is not «no PIN» and not a network drop: the equipment cannot do it (PlatformNull). */
    function unsupported(res) {
      return !res.ok && res.status !== 0 && res.data.error !== "cancelled" && res.data.error !== "admin_required";
    }

    return {
      ready: false,
      tab: "wifi",
      scanning: false,
      scanned: false,
      wifiOff: false,         // the scan is not available on this equipment
      conn: { state: "none", name: "" },
      nets: [],
      busy: "",               // text while connecting / disconnecting
      hostOff: false,
      host: "",               // «pianoled»
      hostLoaded: false,
      libraryUrl: "",         // the library for a computer, by IP and by name
      libraryName: "",
      hotspotPw: "",
      showPw: false,
      _timer: null,

      init: function () {
        T.adminPageInit(this, function () { this.scan(); this.loadHost(); });
      },

      // ------------------------------------------------------------ loading
      scan: function () {
        var self = this;
        this.scanning = true;
        return T.adminGet("/api/get_wifi_list").then(function (res) {
          self.scanning = false;
          if (res.ok) {
            self.wifiOff = false;
            self.conn = readConnection(res.data);
            self.nets = cleanNetworks(res.data.wifi_list);
            self.scanned = true;
          } else if (unsupported(res)) {
            self.wifiOff = true; self.nets = []; self.scanned = true;
          } else if (res.data.error !== "cancelled") {
            T.toast(T.errorText(res.data.error));
          }
        });
      },
      loadHost: function () {
        var self = this;
        T.api("/api/get_local_address").then(function (res) {
          if (res.ok && res.data.success !== false && typeof res.data.local_address === "string") {
            self.hostOff = false; self.host = hostName(res.data.local_address);
          } else {
            self.hostOff = true; self.host = "";
          }
          self.hostLoaded = true;
        });
        T.adminGet("/touch/api/admin/address").then(function (res) {
          self.libraryUrl = (res.ok && res.data.url) || "";
          self.libraryName = (res.ok && res.data.name_url) || "";
        });
        // Guarded read: the password is never in the open get_settings
        T.adminGet("/api/get_hotspot_password").then(function (res) {
          self.hotspotPw = res.ok && typeof res.data.hotspot_password === "string" ? res.data.hotspot_password : "";
        });
      },
      setTab: function (name) { this.tab = name; },

      // ------------------------------------------------------------ texts
      status: function () {
        var c = this.conn;
        if (c.state === "wifi") return "Conectado a: " + c.name;
        if (c.state === "hotspot") return "Sin Wi-Fi: el equipo tiene su propio punto de acceso «" + c.name + "»";
        if (c.state === "wired") return "Conectado por cable";
        return "Sin Wi-Fi";
      },
      isConnected: function (n) { return this.conn.state === "wifi" && this.conn.name === n.name; },
      address: function () { return this.host ? "http://" + this.host + ".local" : ""; },
      pwShown: function () { return this.showPw ? this.hotspotPw : "••••••••"; },
      hotspotName: function () { return HOTSPOT_NAME; },
      barOn: function (n, i) { return i < n.bars; },

      // ------------------------------------------------------------ Wi-Fi
      pick: function (n) {
        var self = this;
        if (this.busy || this.isConnected(n)) return;
        T.requestText({
          plain: true,
          title: "Clave de «" + shortName(n.name) + "»",
          symbols: true, allowEmpty: true, max: WIFI_MAX, value: "",
          submit: validateWifiPassword
        }).then(function (pw) {
          if (pw === null) return;
          return T.confirmAsk({
            title: "¿Conectar a «" + shortName(n.name, 28) + "»?",
            text: "Esta pantalla seguirá funcionando, pero el móvil y el ordenador se quedarán sin conexión con el equipo: tendrán que conectarse a la misma red. Puede tardar un minuto.",
            okLabel: "Conectar"
          }).then(function (yes) { if (yes) self.connect(n, pw); });
        });
      },
      connect: function (n, pw) {
        var self = this;
        this.busy = "Conectando a «" + shortName(n.name, 28) + "»… puede tardar un minuto";
        T.adminGet("/api/change_setting?setting_name=connect_to_wifi&value=" + encodeURIComponent(n.name) +
                   "&second_value=" + encodeURIComponent(pw)).then(function (res) {
          self.busy = "";
          if (res.ok && res.data.success === true) {
            T.toast("Conectado a «" + shortName(n.name, 28) + "»");
          } else if (!res.ok && res.data.error === "cancelled") {
            return;
          } else {
            T.toast("No se ha podido conectar. Mira la clave. El equipo vuelve a crear su punto de acceso.");
          }
          return self.scan();
        });
      },
      disconnect: function () {
        var self = this;
        if (this.busy) return;
        T.confirmAsk({
          title: "¿Dejar el Wi-Fi?",
          text: "El equipo dejará esta red y creará su propio punto de acceso «" + HOTSPOT_NAME + "». Esta pantalla seguirá funcionando, pero el móvil y el ordenador tendrán que conectarse a ese punto de acceso.",
          okLabel: "Desconectar", danger: true
        }).then(function (yes) {
          if (!yes) return;
          self.busy = "Creando el punto de acceso…";
          return T.adminGet("/api/change_setting?setting_name=disconnect_wifi&value=0").then(function (res) {
            self.busy = "";
            if (res.ok && res.data.success !== false) T.toast("Punto de acceso creado");
            else if (res.data.error !== "cancelled") T.toast(unsupported(res) ? "No disponible en este equipo" : T.errorText(res.data.error));
            return self.scan();
          });
        });
      },

      // ------------------------------------------------------------ name and hotspot
      changeHost: function () {
        var self = this;
        T.requestText({
          plain: true,
          title: "Nombre del equipo (sin .local)",
          symbols: true, max: HOST_MAX, value: this.host,
          submit: validateHostName
        }).then(function (name) {
          if (name === null || name === self.host) return;
          return T.confirmAsk({
            title: "¿Llamarla «" + shortName(name, 28) + "»?",
            text: "Desde ahora entrarás con http://" + name + ".local. Los favoritos y accesos antiguos del móvil y del Mac dejarán de funcionar.",
            okLabel: "Cambiar"
          }).then(function (yes) {
            if (!yes) return;
            return T.adminCall("/api/change_local_address", { new_name: name }).then(function (res) {
              if (res.ok && res.data.success === true) {
                self.host = hostName(res.data.new_address || name + ".local");
                T.toast("Nombre cambiado: " + self.address());
              } else if (res.data.error === "cancelled") {
                return;
              } else if (res.status === 400) {
                T.toast("Ese nombre no vale. Usa letras, números y guiones.");
              } else {
                T.toast("No se ha podido cambiar el nombre");
              }
              if (!(res.ok && res.data.success === true)) self.loadHost();
            });
          });
        });
      },
      changeHotspotPassword: function () {
        var self = this;
        T.requestText({
          plain: true,
          title: "Nueva clave del punto de acceso",
          symbols: true, max: WIFI_MAX, value: "",
          submit: validateHotspotPassword
        }).then(function (pw) {
          if (pw === null) return;
          var leaving = self.conn.state === "wifi";
          return T.confirmAsk({
            title: "¿Cambiar la clave?",
            text: "El equipo apaga y vuelve a encender su punto de acceso «" + HOTSPOT_NAME + "»." +
                  (leaving ? " Si ahora está en un Wi-Fi, puede dejarlo." : "") +
                  " El móvil y el Mac tendrán que conectarse con la clave nueva.",
            okLabel: "Cambiar", danger: true
          }).then(function (yes) {
            if (!yes) return;
            self.busy = "Cambiando la clave…";
            return T.adminGet("/api/change_setting?setting_name=hotspot_password&value=" + encodeURIComponent(pw)).then(function (res) {
              self.busy = "";
              if (res.ok && res.data.success === true) {
                self.hotspotPw = pw;
                T.toast("Clave cambiada");
              } else if (res.data.error !== "cancelled") {
                T.toast(self.wifiOff ? "No disponible en este equipo" : "No se ha podido cambiar la clave");
              }
              self.loadHost();
              return self.scan();
            });
          });
        });
      }
    };
  }

  if (typeof window !== "undefined") window.adminRed = adminRed;
})(typeof window !== "undefined" ? window : globalThis);
