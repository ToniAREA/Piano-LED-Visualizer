/* Touch-screen UI: API client, PIN pad, on-screen keyboard, dialogs and page components.
   Alpine.js 2.7 syntax (x-data="factory()"). User-provided text (names) is only ever
   written with x-text / textContent, never innerHTML. */
(function () {
  "use strict";

  var MAX_NAME = 20;
  var PIN_MIN = 4;
  var PIN_MAX = 8;
  var pinOverlayOpen = false;  // true while the PIN pad overlay is on screen

  var ERRORS = {
    empty: "Escribe un nombre",
    too_long: "Como mucho " + MAX_NAME + " letras",
    duplicate: "Ya hay alguien con ese nombre",
    wrong_pin: "PIN incorrecto. Prueba otra vez",
    invalid_pin: "El PIN tiene que tener de 4 a 8 números",
    pin_already_set: "Ya hay un PIN creado",
    not_found: "Ese usuario ya no existe",
    no_profile: "Primero elige quién va a tocar",
    backup_failed: "No se pudo hacer la copia de seguridad",
    no_piano: "No veo el piano. Comprueba el cable y que esté encendido",
    not_playing: "La canción no está sonando",
    invalid_theme: "Ese tema no existe",
    invalid_avatar: "Ese avatar no existe",
    admin_required: "Hace falta el PIN de administrador",
    cancelled: "Hace falta el PIN de administrador",
    invalid_song: "Esa canción no se puede usar",
    invalid_color: "Ese color no se puede usar",
    exists: "Ya hay una canción con ese nombre",
    not_midi: "El archivo no es un MIDI válido",
    too_large: "El archivo es demasiado grande (máx. 5 MB)",
    song_in_use: "Esa canción está sonando; párala primero",
    invalid_field: "Algún dato no es válido",
    catalog_error: "No se pudo guardar el catálogo",
    bad_name: "Cambia el nombre del archivo: no puede llevar & # % + ' \"",
    list_exists: "Ya hay una lista con ese nombre",
    list_limit: "Ya hay demasiadas listas. Borra alguna",
    no_list: "Esa lista ya no existe",
    no_songs: "Aquí no hay canciones todavía",
    busy: "Alguien está practicando ahora",
    network: "No hay conexión con el piano. Prueba otra vez"
  };

  function errorText(code) {
    return ERRORS[code] || "Algo ha fallado. Prueba otra vez";
  }

  function tooLong(max) { return "Como mucho " + max + " letras"; }

  // ---------------------------------------------------------------- API client
  function api(path, body) {
    var opts = { method: body === undefined ? "GET" : "POST", credentials: "same-origin", headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    return send(path, opts);
  }

  /** fetch() resolving {ok, status, data}; a network failure gives status 0, error "network". */
  function send(path, opts) {
    return fetch(path, opts).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (data) {
        return { ok: r.ok, status: r.status, data: data || {} };
      });
    }, function () {
      return { ok: false, status: 0, data: { error: "network" } };
    });
  }

  function goFirstPin() { window.location.href = "/touch/primer-pin"; }

  /** Run send() against a guarded endpoint; on admin_required ask for the PIN and retry once. */
  function adminRequest(send) {
    return send().then(function (res) {
      if (res.status === 403 && res.data.error === "admin_required") {
        return requestPin().then(function (ok) {
          if (!ok) return { ok: false, status: 403, data: { error: "cancelled" } };
          return send();
        });
      }
      return res;
    }).then(function (res) {
      if (res.data.error === "pin_not_set") goFirstPin();
      return res;
    });
  }

  /** POST to a guarded admin endpoint (PIN pad + one retry when the session has expired). */
  function adminCall(path, body) {
    var payload = body === undefined ? {} : body;
    return adminRequest(function () { return api(path, payload); });
  }

  /** POST a file as multipart field "file" to a guarded endpoint (PIN pad + one retry, like adminCall). */
  function adminUpload(path, file) {
    return adminRequest(function () {
      var form = new FormData();
      form.append("file", file, file.name);
      return send(path, { method: "POST", credentials: "same-origin", body: form });
    });
  }

  /** GET a guarded endpoint, e.g. the original /api/change_setting?setting_name=… */
  function adminGet(path) {
    return adminRequest(function () { return api(path); });
  }

  /** GET a guarded endpoint that answers plain text (the logs): data.text is the body; JSON errors still arrive as data. */
  function adminText(path) {
    return adminRequest(function () {
      return fetch(path, { credentials: "same-origin" }).then(function (r) {
        var json = /json/i.test(r.headers.get("content-type") || "");
        return r.text().then(function (t) {
          var data = {};
          if (json) { try { data = JSON.parse(t) || {}; } catch (e) { data = {}; } } else { data = { text: t }; }
          return { ok: r.ok, status: r.status, data: data };
        });
      }, function () {
        return { ok: false, status: 0, data: { error: "network" } };
      });
    });
  }

  /** Resolve true when this browser is (or becomes, after the PIN) an admin session. */
  function ensureAdmin() {
    return api("/touch/api/admin/status").then(function (res) {
      if (!res.ok) { toast(errorText("network")); return false; }
      if (!res.data.pin_set) { goFirstPin(); return false; }
      if (res.data.is_admin) return true;
      return requestPin();
    });
  }

  // ------------------------------------------------------------ screen brightness
  // One finger up or down changes the light of the Pi's screen, except where that
  // movement already does something (a list that scrolls, a slider).

  /** Which way a finger moved from its start: "x", "y" or null (not enough yet). */
  function swipeAxis(dx, dy) {
    dx = Math.abs(dx); dy = Math.abs(dy);
    if (dx >= 8 && dx >= dy) return "x";
    return dy >= 16 && dy > 1.5 * dx ? "y" : null;
  }

  function usesVertical(el) {
    for (; el && el !== document.documentElement; el = el.parentElement) {
      if (el.matches("input, textarea, select, .song-bar")) return true;
      var cs = getComputedStyle(el);
      if (cs.touchAction === "none" && !el.matches(".staff-view")) return true;
      if (/auto|scroll/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 1) return true;
    }
    return false;
  }

  function initBrightness() {
    var value = document.body.getAttribute("data-light");
    if (value === null || value === "") return;    // not the Pi's screen
    var level = Number(value), start = null, box = null, hideTimer = 0;
    var sending = false, wanted = null;

    function push() {
      if (sending || wanted === null) return;
      var next = wanted;
      wanted = null;
      sending = true;
      api("/touch/api/screen", { level: next }).then(function () { sending = false; push(); });
    }

    function show() {
      if (!box) {
        box = document.createElement("div");
        box.className = "light-box";
        var icon = document.createElement("span");
        icon.textContent = "☀";
        var bar = document.createElement("div");
        bar.appendChild(document.createElement("i"));
        box.appendChild(icon);
        box.appendChild(bar);
        document.body.appendChild(box);
      }
      box.querySelector("i").style.height = level + "%";
      box.classList.add("on");
      clearTimeout(hideTimer);
      hideTimer = setTimeout(function () { box.classList.remove("on"); }, 900);
    }

    document.addEventListener("touchstart", function (e) {
      var t = e.touches[0];
      start = e.touches.length === 1 && !usesVertical(e.target)
        ? { x: t.clientX, y: t.clientY, level: level, on: false } : null;
    }, { passive: true, capture: true });

    document.addEventListener("touchmove", function (e) {
      if (!start) return;
      if (e.touches.length !== 1) { start = null; return; }
      var t = e.touches[0];
      if (!start.on) {
        var axis = swipeAxis(t.clientX - start.x, t.clientY - start.y);
        if (axis === "x") start = null;
        if (axis !== "y") return;
        start.on = true;
        start.y = t.clientY;       // no jump when it begins
      }
      if (e.cancelable) e.preventDefault();
      level = Math.round(Math.max(0, Math.min(100,
        start.level + (start.y - t.clientY) / (window.innerHeight * 0.6) * 100)));
      wanted = level;
      push();
      show();
    }, { passive: false, capture: true });

    ["touchend", "touchcancel"].forEach(function (name) {
      document.addEventListener(name, function () { start = null; }, { passive: true, capture: true });
    });
  }

  if (typeof document !== "undefined" && document.addEventListener) {
    document.addEventListener("DOMContentLoaded", initBrightness);
  }

  /** The QR of the library, for a phone, a tablet or a computer (_qr.html). */
  function openQr() {
    adminGet("/touch/api/admin/address").then(function (res) {
      if (res.ok && res.data.qr) window.dispatchEvent(new CustomEvent("qr-open", { detail: res.data }));
      else if (res.data.error !== "cancelled") toast(res.ok ? "No hay red. Conecta el equipo a la Wi-Fi en «Red»" : errorText(res.data.error));
    });
  }

  function qrBox() {
    return {
      open: false, url: "", scale: "", path: "",
      start: function (d) {
        this.url = d.url;
        this.scale = "scale(" + 100 / d.qr.size + ")";
        this.path = d.qr.path;
        this.open = true;
      },
      close: function () { this.open = false; }
    };
  }

  // ---------------------------------------------------------- overlay requests
  function ask(eventName, detail) {
    return new Promise(function (resolve) {
      detail.resolve = resolve;
      window.dispatchEvent(new CustomEvent(eventName, { detail: detail }));
    });
  }

  /** Open the PIN pad. mode "login" (default) or "change". Resolves true on success. */
  function requestPin(opts) {
    return ask("pin-request", { mode: (opts && opts.mode) || "login" });
  }

  /** Open the keyboard. opts.submit(text) resolves null to accept or an error message.
      opts.allowEmpty: OK with nothing typed resolves "" (cancel still resolves null).
      opts.max: longest text accepted (default MAX_NAME).
      opts.symbols: adds a «123» layer with digits, punctuation and ü (off by default). */
  function requestText(opts) {
    return ask("keyboard-request", opts || {});
  }

  function confirmAsk(opts) {
    return ask("confirm-request", opts || {});
  }

  function toast(text) {
    window.dispatchEvent(new CustomEvent("toast", { detail: { text: text } }));
  }

  /** Show a toast after the next page load (survives location changes). */
  function toastNextPage(text) {
    try { window.sessionStorage.setItem("touchToast", text); } catch (e) { /* private mode */ }
  }

  /** Ask for a name with the keyboard and create the user. Resolves the name or null. */
  function createUserDialog() {
    return requestText({
      title: "Nombre del nuevo usuario",
      submit: function (name) {
        return adminCall("/touch/api/admin/profiles", { name: name }).then(function (res) {
          return res.ok ? null : errorText(res.data.error);
        });
      }
    });
  }

  // ------------------------------------------------------------------ PIN pad
  var PIN_STEPS = {
    login: { title: "PIN de administrador", help: "Solo para adultos: crear usuarios y cambiar ajustes." },
    create: { title: "Crea el PIN", help: "Elige de 4 a 8 números que recuerdes. Los niños no deben saberlo." },
    repeat: { title: "Repite el PIN", help: "Escríbelo otra vez para comprobar que es el mismo." },
    current: { title: "PIN actual", help: "Para cambiar el PIN, escribe primero el que tienes ahora." },
    "new": { title: "PIN nuevo", help: "De 4 a 8 números." },
    repeatNew: { title: "Repite el PIN nuevo", help: "Escríbelo otra vez para comprobar que es el mismo." }
  };

  function pinPad(config) {
    config = config || {};
    return {
      inline: !!config.inline,
      open: !!config.inline,
      mode: config.mode || "login",
      step: config.mode === "create" ? "create" : "login",
      digits: "",
      first: "",
      current: "",
      msg: "",
      msgOk: false,
      busy: false,
      lockLeft: 0,
      resolve: null,
      _timer: null,
      keys: ["1", "2", "3", "4", "5", "6", "7", "8", "9"],

      get title() { return PIN_STEPS[this.step].title; },
      get help() { return PIN_STEPS[this.step].help; },
      get dots() {
        var out = [];
        var n = Math.max(PIN_MIN, this.digits.length);
        for (var i = 0; i < n; i++) out.push({ on: i < this.digits.length, extra: i >= PIN_MIN });
        return out;
      },
      get disabled() { return this.busy || this.lockLeft > 0; },

      start: function (detail) {
        if (this.inline) return;
        if (this.open && this.resolve) this.resolve(false);
        this.mode = detail.mode || "login";
        this.step = this.mode === "change" ? "current" : "login";
        this.resolve = detail.resolve;
        this.digits = this.first = this.current = "";
        this.msg = "";
        this.open = true;
        pinOverlayOpen = true;
        this.checkLock();
      },
      checkLock: function () {
        var self = this;
        api("/touch/api/admin/status").then(function (res) {
          if (res.ok && res.data.locked_seconds > 0) self.lock(res.data.locked_seconds);
        });
      },
      close: function (result) {
        this.open = this.inline;
        if (!this.inline) pinOverlayOpen = false;
        clearInterval(this._timer);
        this.lockLeft = 0;
        this.msg = "";
        this.digits = "";
        if (this.resolve) { var r = this.resolve; this.resolve = null; r(result); }
      },
      cancel: function () { this.close(false); },
      press: function (d) {
        if (this.disabled) return;
        if (this.digits.length >= PIN_MAX) return;
        this.digits += d;
        if (!this.msgOk) this.msg = "";
      },
      back: function () {
        if (this.disabled) return;
        this.digits = this.digits.slice(0, -1);
      },
      onKey: function (e) {
        if (!this.open || (!this.inline && !this.resolve)) return;
        if (/^[0-9]$/.test(e.key)) this.press(e.key);
        else if (e.key === "Backspace") this.back();
        else if (e.key === "Enter") this.ok();
        else if (e.key === "Escape" && !this.inline) this.cancel();
        else return;
        e.preventDefault();
        e.stopImmediatePropagation();  // the PIN pad owns this key, whatever the listener order
      },
      fail: function (text) {
        this.msg = text;
        this.msgOk = false;
        this.digits = "";
        var box = this.$refs.box;
        if (box) {
          box.classList.remove("shake");
          void box.offsetWidth;
          box.classList.add("shake");
        }
      },
      lock: function (seconds) {
        var self = this;
        this.lockLeft = Math.ceil(seconds);
        this.digits = "";
        clearInterval(this._timer);
        var tick = function () {
          if (self.lockLeft <= 0) { clearInterval(self._timer); self.msg = ""; return; }
          self.msg = "Demasiados intentos. Espera " + self.lockLeft + " s.";
          self.lockLeft -= 1;
        };
        tick();
        this._timer = setInterval(tick, 1000);
      },
      handle: function (res) {
        if (res.data.error === "locked") { this.lock(res.data.locked_seconds || 60); return true; }
        if (res.data.error === "pin_not_set") { goFirstPin(); return true; }
        return false;
      },
      ok: function () {
        if (this.disabled) return;
        if (this.digits.length < PIN_MIN) { this.fail("Mínimo " + PIN_MIN + " números"); return; }
        var pin = this.digits;
        var self = this;
        if (this.step === "login") {
          this.busy = true;
          api("/touch/api/admin/login", { pin: pin }).then(function (res) {
            self.busy = false;
            if (res.ok) { self.close(true); return; }
            if (!self.handle(res)) self.fail(errorText(res.data.error));
          });
        } else if (this.step === "current") {
          this.current = pin;
          this.digits = "";
          this.step = "new";
        } else if (this.step === "create" || this.step === "new") {
          this.first = pin;
          this.digits = "";
          this.step = this.step === "create" ? "repeat" : "repeatNew";
        } else if (this.step === "repeat" || this.step === "repeatNew") {
          if (pin !== this.first) {
            this.step = this.step === "repeat" ? "create" : "new";
            this.first = "";
            this.fail("No coinciden. Empieza otra vez");
            return;
          }
          this.busy = true;
          if (this.step === "repeat") this.submitFirst(pin); else this.submitChange(pin);
        }
      },
      submitFirst: function (pin) {
        var self = this;
        api("/touch/api/admin/first_pin", { pin: pin }).then(function (res) {
          if (res.data && res.data.error === "pin_already_set") {
            toastNextPage("Ya hay un PIN de administrador");
            window.location.href = "/touch";
            return;
          }
          if (res.ok) {
            self.msg = "¡PIN creado!";
            self.msgOk = true;
            toastNextPage("¡Listo! Ahora crea los usuarios con «+ Nuevo»");
            setTimeout(function () { window.location.href = "/touch"; }, 700);
            return;
          }
          self.busy = false;
          self.step = "create";
          self.fail(errorText(res.data.error));
        });
      },
      submitChange: function (pin) {
        var self = this;
        api("/touch/api/admin/change_pin", { current: this.current, "new": pin }).then(function (res) {
          self.busy = false;
          if (res.ok) { self.close(true); return; }
          if (res.data.error === "admin_required") {
            self.close(false);
            toast("La sesión de administración ha caducado. Prueba otra vez");
            return;
          }
          if (self.handle(res)) { self.step = "current"; return; }
          self.step = res.data.error === "wrong_pin" ? "current" : "new";
          self.fail(res.data.error === "wrong_pin" ? "El PIN actual no es correcto." : errorText(res.data.error));
        });
      }
    };
  }

  // ------------------------------------------------------- on-screen keyboard
  var ACCENTS = { a: "á", e: "é", i: "í", o: "ó", u: "ú" };
  // Second layer («123»), only when requestText({symbols: true}): digits, punctuation and ü.
  // Four rows of at most 10 keys (each ≥ 48 px wide) so Wi-Fi passwords can be typed.
  var SYMBOL_ROWS = [
    ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
    ["@", "#", "$", "%", "&", "*", "+", "=", "/", "\\"],
    ["-", "_", "(", ")", "[", "]", ":", ";", "\"", "'"],
    [".", ",", "!", "?", "ñ", "ü"]
  ];
  var SYMBOL_CHARS = "1234567890@#$%&*+=/\\-_()[]:;\"'.,!?";

  /** True when a physical key may be typed: letters always, digits/punctuation only with symbols. */
  function keyAllowed(ch, symbols) {
    if (typeof ch !== "string" || ch.length !== 1) return false;
    if (/[a-zñáéíóúü]/i.test(ch)) return true;
    return !!symbols && SYMBOL_CHARS.indexOf(ch) >= 0;
  }

  function onScreenKeyboard() {
    return {
      open: false,
      title: "",
      value: "",
      shift: false,
      accent: false,
      msg: "",
      busy: false,
      submit: null,
      resolve: null,
      allowEmpty: false,
      max: MAX_NAME,
      symbols: false,     // requestText({symbols: true}) adds the «123» layer
      layer: "abc",       // abc | 123
      symbolRows: SYMBOL_ROWS,
      rows: [
        ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
        ["a", "s", "d", "f", "g", "h", "j", "k", "l", "ñ"],
        ["z", "x", "c", "v", "b", "n", "m", "´"]
      ],

      init: function () {
        // Long texts (song titles) overflow the field: keep its end, where typing happens, in view.
        var self = this;
        this.$watch("value", function () {
          self.$nextTick(function () {
            var field = self.$refs.field;
            if (field) field.scrollLeft = field.scrollWidth;
          });
        });
      },
      label: function (k) { return k === "´" ? "´" : (this.shift ? k.toUpperCase() : k); },
      start: function (detail) {
        if (this.open && this.resolve) this.resolve(null);
        this.title = detail.title || "Escribe";
        this.value = detail.value || "";
        this.submit = detail.submit || null;
        this.allowEmpty = !!detail.allowEmpty;
        this.max = detail.max > 0 ? detail.max : MAX_NAME;
        this.symbols = !!detail.symbols;
        this.plain = !!detail.plain;  // passwords and host names: no automatic capital letters
        this.layer = "abc";
        this.resolve = detail.resolve;
        this.msg = "";
        this.accent = false;
        this.busy = false;
        this.autoShift();
        this.open = true;
      },
      autoShift: function () {
        this.shift = !this.plain && (this.value.length === 0 || this.value.slice(-1) === " ");
      },
      type: function (k) {
        if (this.busy) return;
        if (k === "´") { this.accent = !this.accent; return; }
        if (this.value.length >= this.max) { this.msg = tooLong(this.max); return; }
        var ch = this.accent && ACCENTS[k] ? ACCENTS[k] : k;
        this.accent = false;
        this.value += this.shift ? ch.toUpperCase() : ch;
        this.msg = "";
        this.autoShift();
      },
      space: function () {
        // Plain mode (Wi-Fi keys, names): spaces are part of the text, so edge and double spaces are allowed
        if (this.busy || (!this.plain && (this.value.length === 0 || this.value.slice(-1) === " "))) return;
        if (this.value.length >= this.max) { this.msg = tooLong(this.max); return; }
        this.value += " ";
        this.autoShift();
      },
      back: function () {
        if (this.busy) return;
        this.value = this.value.slice(0, -1);
        this.msg = "";
        this.autoShift();
      },
      toggleShift: function () { this.shift = !this.shift; },
      toggleLayer: function () { if (this.symbols) this.layer = this.layer === "abc" ? "123" : "abc"; },
      cancel: function () { this.finish(null); },
      finish: function (result) {
        this.open = false;
        if (this.resolve) { var r = this.resolve; this.resolve = null; r(result); }
      },
      ok: function () {
        if (this.busy) return;
        var text = this.plain ? this.value : this.value.trim();
        if (!text && this.allowEmpty) { this.finish(""); return; }
        if (!text) { this.msg = errorText("empty"); return; }
        if (!this.submit) { this.finish(text); return; }
        var self = this;
        this.busy = true;
        Promise.resolve(this.submit(text)).then(function (err) {
          self.busy = false;
          if (err) self.msg = err; else self.finish(text);
        });
      },
      onKey: function (e) {
        // While the PIN pad is on top (or a submit is pending) the keys belong to it.
        if (!this.open || this.busy || pinOverlayOpen || e.defaultPrevented) return;
        if (e.key === "Enter") this.ok();
        else if (e.key === "Escape") this.cancel();
        else if (e.key === "Backspace") this.back();
        else if (e.key === " ") this.space();
        else if (keyAllowed(e.key, this.symbols)) {
          if (this.value.length >= this.max) { this.msg = tooLong(this.max); }
          else { this.value += e.key; this.msg = ""; this.autoShift(); }
        } else return;
        e.preventDefault();
      }
    };
  }

  // ----------------------------------------------------------- confirm, toast
  function confirmBox() {
    return {
      open: false, title: "", text: "", okLabel: "Aceptar", danger: false, resolve: null,
      start: function (d) {
        if (this.open && this.resolve) this.resolve(false);
        this.title = d.title || "";
        this.text = d.text || "";
        this.okLabel = d.okLabel || "Aceptar";
        this.danger = !!d.danger;
        this.resolve = d.resolve;
        this.open = true;
      },
      answer: function (v) {
        this.open = false;
        if (this.resolve) { var r = this.resolve; this.resolve = null; r(v); }
      }
    };
  }

  function toastBox() {
    return {
      text: "", visible: false, _t: null,
      init: function () {
        var pending = null;
        try {
          pending = window.sessionStorage.getItem("touchToast");
          window.sessionStorage.removeItem("touchToast");
        } catch (e) { /* private mode */ }
        pending = pending || document.body.getAttribute("data-toast");
        if (pending) this.show(pending);
      },
      show: function (text) {
        var self = this;
        this.visible = false;
        this.text = text;
        this.$nextTick(function () { self.visible = true; });
        document.body.classList.add("toast-on");
        clearTimeout(this._t);
        this._t = setTimeout(function () {
          self.visible = false;
          document.body.classList.remove("toast-on");
        }, 2800);
      }
    };
  }

  /** Flip component.noteNames now and save it in the profile; put it back on failure. */
  function toggleNoteNames(component) {
    var want = !component.noteNames;
    component.noteNames = want;
    return api("/touch/api/me/prefs", { note_names: want }).then(function (res) {
      if (res.ok) return true;
      component.noteNames = !want;
      if (res.data.error === "no_profile") { window.location.href = "/touch"; return false; }
      toast(errorText(res.data.error));
      return false;
    });
  }

  // -------------------------------------------------------------------- pages
  /** «Luces» on the picker: effects for the strip while nobody plays (lib/ambient.py). */
  function ambientLights(config) {
    var asked = 0;            // only the answer to the last tap counts
    var queue = Promise.resolve();        // one request at a time: quick taps arrive in order
    return {
      effect: config.effect, speed: config.speed, brightness: config.brightness, names: config.names, open: false,
      send: function (body) {
        var self = this, turn = ++asked, before = { effect: this.effect, speed: this.speed, brightness: this.brightness };
        Object.keys(body).forEach(function (k) { self[k] = body[k]; });
        queue = queue.then(function () { return api("/touch/api/ambient", body); }).then(function (res) {
          if (turn !== asked) return;
          self.effect = res.ok ? res.data.effect : before.effect;
          self.speed = res.ok ? res.data.speed : before.speed;
          self.brightness = res.ok ? res.data.brightness : before.brightness;
          if (!res.ok) toast(errorText(res.data.error));
        });
        return queue;
      },
      set: function (effect) { return this.send({ effect: effect }); },
      faster: function (delta) {
        var next = Math.max(1, Math.min(10, this.speed + delta));
        if (next !== this.speed) return this.send({ speed: next });
      },
      brighter: function (delta) {
        var next = Math.max(5, Math.min(100, Math.round((this.brightness + delta) / 5) * 5));
        if (next !== this.brightness) return this.send({ brightness: next });
      }
    };
  }

  /** One component for the whole page: a nested x-data can't see the functions of the outer one. */
  function pickerPage(ambient) {
    return Object.assign(ambientLights(ambient), {
      busy: false,
      choose: function (id, el) {
        if (this.busy) return;
        this.busy = true;
        el.classList.add("is-chosen");
        var self = this;
        api("/touch/api/select", { profile_id: id }).then(function (res) {
          if (res.ok) {
            // ?cancion=…: the library sent us here to play that song
            var song = new URLSearchParams(window.location.search).get("cancion");
            setTimeout(function () {
              window.location.href = song ? "/touch/practica?song=" + encodeURIComponent(song) : "/touch/canciones";
            }, 260);
            return;
          }
          self.busy = false;
          el.classList.remove("is-chosen");
          if (res.data.error === "not_found") { window.location.reload(); return; }
          toast(errorText(res.data.error));
        });
      },
      newProfile: function () {
        ensureAdmin().then(function (ok) {
          if (!ok) return null;
          return createUserDialog().then(function (name) {
            // The picker is kid-facing: never leave the adult session open here.
            return api("/touch/api/admin/logout", {}).then(function () { return name; });
          });
        }).then(function (name) {
          if (!name) return;
          toastNextPage("Hola, " + name + ". Toca tu tarjeta para empezar");
          window.location.reload();
        });
      },
      settings: function () {
        ensureAdmin().then(function (ok) {
          if (ok) window.location.href = "/touch/admin";
        });
      }
    });
  }

  function profilePage(initial) {
    return {
      theme: initial.theme,
      avatar: initial.avatar,
      avatarBase: initial.avatarBase,
      noteNames: initial.noteNames !== false,
      toggleNoteNames: function () { toggleNoteNames(this); },
      save: function (field, value) {
        var previous = this[field];
        if (previous === value) return;
        this[field] = value;
        if (field === "theme") document.documentElement.setAttribute("data-theme", value);
        var body = {};
        body[field] = value;
        var self = this;
        api("/touch/api/me/prefs", body).then(function (res) {
          if (res.ok) return;
          if (res.data.error === "no_profile") { window.location.href = "/touch"; return; }
          self[field] = previous;
          if (field === "theme") document.documentElement.setAttribute("data-theme", previous);
          toast(errorText(res.data.error));
        });
      }
    };
  }

  function adminUsers() {
    return {
      ready: false,
      profiles: [],
      avatarBase: "/static/touch/avatars/",
      init: function () {
        var self = this;
        ensureAdmin().then(function (ok) {
          if (!ok) { window.location.href = "/touch"; return; }
          self.ready = true;
          self.load();
        });
      },
      load: function () {
        var self = this;
        return api("/touch/api/profiles").then(function (res) {
          if (res.ok) self.profiles = res.data.profiles;
          else toast(errorText(res.data.error));
        });
      },
      initial: function (name) { return (name || "?").charAt(0).toUpperCase(); },
      create: function () {
        var self = this;
        createUserDialog().then(function (name) {
          if (!name) return;
          self.load();
          toast("Usuario «" + name + "» creado");
        });
      },
      rename: function (p) {
        var self = this;
        requestText({
          title: "Nuevo nombre",
          value: p.name,
          submit: function (name) {
            if (name === p.name) return null;
            return adminCall("/touch/api/admin/profiles/" + p.id + "/rename", { name: name }).then(function (res) {
              return res.ok ? null : errorText(res.data.error);
            });
          }
        }).then(function (name) {
          if (!name || name === p.name) return;
          self.load();
          toast("Ahora se llama «" + name + "»");
        });
      },
      remove: function (p) {
        var self = this;
        confirmAsk({
          title: "¿Borrar a " + p.name + "?",
          text: "También se borran sus puntuaciones y favoritas. No se puede deshacer.",
          okLabel: "Borrar",
          danger: true
        }).then(function (yes) {
          if (!yes) return null;
          return adminCall("/touch/api/admin/profiles/" + p.id + "/delete");
        }).then(function (res) {
          if (!res) return;
          if (res.ok) toast("Usuario borrado");
          else if (res.data.error !== "cancelled") toast(errorText(res.data.error));
          self.load();
        });
      },
    };
  }

  /** Change the admin PIN: current PIN, new PIN, repeat (the PIN pad's "change" mode). */
  function changePinFlow() {
    return ensureAdmin().then(function (ok) {
      if (!ok) return false;
      return requestPin({ mode: "change" });
    }).then(function (changed) {
      if (changed) toast("PIN cambiado");
      return changed;
    });
  }

  /** The one way out of the admin area (hub back, «Salir», return after a restart): end the
      admin session on the server, then go to the picker. text: toast shown there (null: none). */
  function leaveAdmin(text) {
    return api("/touch/api/admin/logout", {}).then(function () {
      if (text) toastNextPage(text);
      window.location.href = "/touch";
    });
  }

  function adminLogout() { return leaveAdmin("Has salido de administración"); }

  /** Shared start of every admin page: ask for the PIN or leave to the picker. */
  function adminPageInit(component, then) {
    ensureAdmin().then(function (ok) {
      if (!ok) { window.location.href = "/touch"; return; }
      component.ready = true;
      if (then) then.call(component);
    });
  }

  function adminHub() {
    return {
      ready: false,
      updateAvailable: false,
      init: function () {
        adminPageInit(this, function () {
          var self = this;
          api("/touch/api/admin/update").then(function (res) {
            self.updateAvailable = !!(res.ok && res.data.supported && res.data.check &&
              res.data.check.state === "available");
          });
        });
      },
      changePin: function () { changePinFlow(); },
      logout: function () { adminLogout(); }
    };
  }

  // Names for hand_colorList indexes 0..7 (8, black, is never offered).
  var HAND_COLOR_NAMES = ["Verde", "Azul", "Naranja", "Amarillo", "Cian", "Magenta", "Rojo", "Blanco"];

  function adminColors() {
    return {
      ready: false,
      busy: false,
      profiles: [],
      palette: [],
      sheet: null,  // { p: profile, hand: "lh" | "rh" } while the palette is open
      avatarBase: "/static/touch/avatars/",
      init: function () { adminPageInit(this, this.load); },
      load: function () {
        var self = this;
        return adminGet("/touch/api/admin/hand_colors").then(function (res) {
          if (res.ok) {
            self.palette = res.data.palette || [];
            self.profiles = res.data.profiles || [];
          } else if (res.data.error === "cancelled") {
            window.location.href = "/touch";
          } else {
            toast(errorText(res.data.error));
          }
        });
      },
      initial: function (name) { return (name || "?").charAt(0).toUpperCase(); },
      colorName: function (i) { return HAND_COLOR_NAMES[i] || "Color " + (i + 1); },
      rgb: function (i) { return this.palette[i] || [128, 128, 128]; },
      dotStyle: function (i) {
        var c = this.rgb(i);
        // Dark ink on light colours (yellow, white, cyan…), light ink on dark ones.
        var light = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] > 150;
        return "background-color: rgb(" + c[0] + ", " + c[1] + ", " + c[2] + "); color: " +
          (light ? "#14182e" : "#ffffff");
      },
      pick: function (p, hand) { if (!this.busy) this.sheet = { p: p, hand: hand }; },
      closeSheet: function () { if (!this.busy) this.sheet = null; },
      otherHand: function () { return this.sheet && this.sheet.hand === "lh" ? "rh" : "lh"; },
      otherHandLabel: function () { return this.otherHand() === "lh" ? "Izquierda" : "Derecha"; },
      sheetTitle: function () {
        if (!this.sheet) return "";
        return (this.sheet.hand === "lh" ? "Mano izquierda" : "Mano derecha") + " de " + this.sheet.p.name;
      },
      choose: function (i) {
        if (!this.sheet || this.busy) return;
        var p = this.sheet.p;
        var hand = this.sheet.hand;
        if (p[hand] === i) { this.sheet = null; return; }
        var body = { profile_id: p.id };
        body[hand] = i;  // only the hand that changed; the server keeps the other one
        var self = this;
        this.busy = true;
        adminCall("/touch/api/admin/hand_colors", body).then(function (res) {
          self.busy = false;
          if (res.ok) {
            p[hand] = i;
            self.sheet = null;
            toast("Colores guardados");
            return;
          }
          if (res.data.error === "cancelled") return;
          if (res.data.error === "not_found") { self.sheet = null; self.load(); }
          toast(errorText(res.data.error));
        });
      }
    };
  }

  // Free lighting. The 8 colours are the server's hand palette (hand_colorList), passed in data-palette.
  function lightColors(el) {
    var palette = [];
    try { palette = JSON.parse(el.getAttribute("data-palette") || "[]"); } catch (e) { palette = []; }
    return palette.map(function (c, i) {
      var hex = c.map(function (v) { return ("0" + Number(v).toString(16)).slice(-2); }).join("").toUpperCase();
      var light = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] > 150;
      return { hex: hex, name: HAND_COLOR_NAMES[i] || "Color " + (i + 1), ink: light ? "#14182e" : "#ffffff" };
    });
  }

  function adminLights() {
    return {
      ready: false,
      colors: [],
      brightness: 50,
      color: null,       // "RRGGBB", "rainbow" or null (nothing chosen / unknown)
      lightMode: null,   // "Normal" | "Fading" | null
      backlight: 0,      // backlight_brightness: what "Apagar luces" leaves lit
      _bright: null,
      init: function () {
        var self = this;
        this.colors = lightColors(this.$el);
        this._bright = PLVLights.serialSender(function (v) {
          return self.setting("brightness", v);     // the animations have their own, on the home screen
        }, function () { self.load(); });
        adminPageInit(this, this.load);
      },
      load: function () {
        var self = this;
        return api("/api/get_settings").then(function (res) {
          if (!res.ok) { toast(errorText(res.data.error)); return; }
          var p = PLVLights.preselect(res.data, self.colors.map(function (c) { return c.hex; }));
          self.brightness = p.brightness;
          self.color = p.color;
          self.lightMode = p.lightMode;
          self.backlight = p.backlight;
        });
      },
      /** GET a guarded endpoint; resolves true on success, else toasts the reason. */
      send: function (path) {
        return adminGet(path).then(function (res) {
          if (res.ok && res.data.success !== false) return true;
          if (!res.ok && res.data.error === "cancelled") return false;  // PIN cancelled: silent
          toast(errorText(res.ok ? "" : res.data.error));
          return false;
        });
      },
      setting: function (name, value) {
        return this.send("/api/change_setting?setting_name=" + name + "&value=" + encodeURIComponent(value));
      },
      stopAnimation: function () {
        return this.send("/api/start_animation?name=stop");
      },
      step: function (delta) {
        var next = PLVLights.stepBrightness(this.brightness, delta);
        if (next === this.brightness) return;
        this.brightness = next;
        this._bright.push(next);
      },
      /** Set the key colour, then stop any animation so it shows on the next key press. */
      applyColor: function (setPromise, value) {
        var self = this;
        return setPromise.then(function (ok) {
          if (!ok) return;
          self.color = value;
          return self.stopAnimation().then(function (stopped) {
            if (stopped) toast("Color guardado: se verá al tocar");
          });
        });
      },
      pickColor: function (c) { this.applyColor(this.setting("led_color", c.hex), c.hex); },
      pickRainbow: function () { this.applyColor(this.setting("color_mode", "Rainbow"), "rainbow"); },
      setMode: function (mode) {
        var self = this;
        this.setting("light_mode", mode).then(function (ok) { if (ok) self.lightMode = mode; });
      },
      lightsOff: function () {
        var self = this;
        this.stopAnimation().then(function (ok) {
          if (!ok) return;
          return new Promise(function (r) { setTimeout(r, 300); }).then(function () {
            return self.setting("clean_ledstrip", 0);
          }).then(function (done) {
            if (done) toast(self.backlight > 0 ? "Luces apagadas (queda la luz de fondo)" : "Luces apagadas");
          });
        });
      }
    };
  }

  var SYSTEM_ACTIONS = {
    restart_visualizer: {
      title: "¿Reiniciar el programa?",
      text: "Las luces y esta pantalla se apagan un momento y vuelven solas. Tarda menos de un minuto.",
      ok: "Reiniciar", wait: "Reiniciando… tarda menos de un minuto",
      fail: "No se ha podido reiniciar el programa.", giveUpMs: 25000, deadlineMs: 180000
    },
    restart_rpi: {
      title: "¿Reiniciar el equipo?",
      text: "Se apaga todo y vuelve a arrancar. Tarda un par de minutos.",
      ok: "Reiniciar", wait: "Reiniciando… tarda un par de minutos",
      fail: "No se ha podido reiniciar el equipo.", giveUpMs: 90000, deadlineMs: 300000
    },
    turnoff_rpi: {
      title: "¿Apagar el equipo?",
      text: "Para volver a encenderla hay que desenchufarla y enchufarla otra vez.",
      ok: "Apagar", wait: "Apagando… cuando se apague la luz verde del equipo, ya puedes desenchufarla",
      fail: "No se ha podido apagar el equipo.", giveUpMs: 90000, deadlineMs: 0  // no deadline: it stays off
    }
  };
  var SYSTEM_POLL_MS = 3000;
  var SYSTEM_POLL_TIMEOUT_MS = 4000;
  var SYSTEM_DOWN_AFTER = 2;  // consecutive failed polls before the server counts as gone
  var SYSTEM_COMMAND_TIMEOUT_MS = 15000;  // a command still pending after this counts as cut off

  /** GET the admin status with a time limit, so polls never pile up. Resolves {ok:false} on failure. */
  function statusWithTimeout(ms) {
    var ctrl = typeof AbortController === "function" ? new AbortController() : null;
    var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, ms) : null;
    var opts = { credentials: "same-origin" };
    if (ctrl) opts.signal = ctrl.signal;
    return fetch("/touch/api/admin/status", opts).then(function (r) {
      return r.json().then(function (data) { return { ok: r.ok, data: data || {} }; });
    }).catch(function () {
      return { ok: false, data: {} };
    }).then(function (res) {
      if (timer) clearTimeout(timer);
      return res;
    });
  }

  // ------------------------------------------------- updates from the fork (Sistema)
  var UPDATE_POLL_MS = 3000;
  var UPDATE_DEADLINE_MS = 20 * 60 * 1000;  // installing components on a Pi can take a while
  var UPDATE_FAIL = {
    requirements_failed: "Se ha descargado, pero no se han podido instalar sus componentes. Reinicia el programa.",
    error: "No se ha podido actualizar. Prueba otra vez más tarde.",
    no_git: "Esta instalación no puede actualizarse sola.",
    up_to_date: "Ya estaba al día."
  };

  /** Hint under «Buscar actualización», from the last check the server made. */
  function updateHint(supported, check, busy) {
    if (busy) return "Buscando una versión nueva…";
    if (!supported) return "No disponible en este equipo.";
    var c = check || {};
    switch (c.state) {
      case "available":
        return "Hay " + c.commits + (c.commits === 1 ? " cambio nuevo" : " cambios nuevos") +
          ". El programa se reinicia al terminar.";
      case "up_to_date": return "Está al día" + (c.version ? " (versión " + c.version + ")" : "") + ".";
      case "error": return "No se ha podido mirar. ¿Hay Internet? Toca para probar otra vez.";
      case "no_git": return "Esta instalación no puede actualizarse sola: usa deploy.sh desde el Mac.";
      case "busy": return "Se está actualizando…";
      default: return "Mira si hay una versión nueva en tu GitHub.";
    }
  }

  /** Full-screen text while installing, from the server's install state. */
  function updateWaitText(state) {
    if (state === "updating") return "Descargando la versión nueva…";
    if (state === "installing") return "Instalando… puede tardar unos minutos. No apagues el equipo";
    if (state === "finished") return "Listo. Reiniciando el programa…";
    return "Preparando la actualización…";
  }

  function adminSystem() {
    return {
      ready: false,
      waiting: null,  // setting name (or "update") while the full-screen message is up
      _poll: null,
      update: { supported: false, check: {} },
      checking: false,
      updateState: "",
      init: function () { adminPageInit(this, this.loadUpdate); },
      waitText: function () {
        if (this.waiting === "update") return updateWaitText(this.updateState);
        return this.waiting ? SYSTEM_ACTIONS[this.waiting].wait : "";
      },
      updateNew: function () { return !!(this.update.supported && this.update.check.state === "available"); },
      updateHint: function () { return updateHint(this.update.supported, this.update.check, this.checking); },
      loadUpdate: function () {
        var self = this;
        return api("/touch/api/admin/update").then(function (res) {
          if (res.ok) self.update = { supported: !!res.data.supported, check: res.data.check || {} };
        });
      },
      updateTap: function () {
        if (this.waiting || this.checking) return;
        if (!this.update.supported) { toast("Las actualizaciones no están disponibles en este equipo"); return; }
        if (this.updateNew()) this.installUpdate(); else this.checkUpdate();
      },
      checkUpdate: function () {
        var self = this;
        this.checking = true;
        adminCall("/touch/api/admin/update/check").then(function (res) {
          self.checking = false;
          if (res.ok) {
            self.update.check = res.data.check || {};
            if (self.update.check.state === "up_to_date") toast("Está al día");
          } else if (res.data.error !== "cancelled") {
            toast(errorText(res.data.error));
          }
        });
      },
      installUpdate: function () {
        var self = this;
        confirmAsk({
          title: "¿Instalar la versión nueva?",
          text: "Se descarga de tu GitHub, se instala y el programa se reinicia solo. Canciones, usuarios " +
            "y ajustes no se tocan. Tarda unos minutos: no apagues el equipo mientras tanto.",
          okLabel: "Instalar"
        }).then(function (yes) {
          if (!yes) return null;
          return api("/touch/api/admin/status");
        }).then(function (before) {
          if (!before) return null;
          // Without the current server_id the restart at the end cannot be seen: don't start.
          if (!before.ok || !before.data.server_id) { toast("No se puede comprobar el estado; prueba otra vez"); return null; }
          return adminCall("/touch/api/admin/update/install").then(function (res) {
            if (res.ok) { self.watchUpdate(before.data.server_id); return; }
            if (res.data.error === "cancelled") return;
            toast(res.data.error === "busy" ? "Ya se está actualizando" : errorText(res.data.error));
          });
        });
      },
      /* Show the progress until the server comes back with a new server_id (restarted on the new
         version), or the update reports a failure, or it takes far too long. */
      watchUpdate: function (serverId) {
        var self = this;
        var startedAt = Date.now();
        var polling = false;
        var version = "";
        var done = function (failText) {
          clearInterval(self._poll);
          self._poll = null;
          self.waiting = null;
          if (failText) toast(failText);
          self.loadUpdate();
        };
        this.waiting = "update";
        this.updateState = "checking";
        this._poll = setInterval(function () {
          if (polling || self.waiting !== "update") return;
          if (Date.now() - startedAt > UPDATE_DEADLINE_MS) {
            done("La actualización tarda demasiado. Prueba a reiniciar el equipo.");
            return;
          }
          polling = true;
          statusWithTimeout(SYSTEM_POLL_TIMEOUT_MS).then(function (st) {
            if (st.ok && st.data.server_id && st.data.server_id !== serverId) {
              clearInterval(self._poll);
              self._poll = null;
              leaveAdmin(version ? "Actualizado a la versión " + version : "Actualizado");
              return null;
            }
            if (!st.ok) return null;  // going down for the restart
            return api("/touch/api/admin/update").then(function (res) {
              if (!res.ok || !res.data.install) return;
              var inst = res.data.install;
              self.updateState = inst.state;
              if (inst.version) version = inst.version;
              if (UPDATE_FAIL[inst.state]) done(UPDATE_FAIL[inst.state]);
            });
          }).then(function () { polling = false; });
        }, UPDATE_POLL_MS);
      },
      run: function (setting) {
        var action = SYSTEM_ACTIONS[setting];
        if (!action || this.waiting) return;
        var self = this;
        ensureAdmin().then(function (ok) {
          if (!ok) return false;
          return confirmAsk({ title: action.title, text: action.text, okLabel: action.ok, danger: true });
        }).then(function (yes) {
          if (!yes) return null;
          return api("/touch/api/admin/status");
        }).then(function (before) {
          if (!before) return;
          // Without the current server_id a restart cannot be told apart from the old process: don't send.
          if (!before.ok || !before.data.server_id) { toast("No se puede comprobar el estado; prueba otra vez"); return; }
          self.start(setting, before.data.server_id);
        });
      },
      /* Send the command and watch the server. Success: it goes away (restart/shutdown under way) or
         answers with a new server_id (restarted). Failure: the command returns an error, or the same
         server keeps answering long after the command returned (e.g. sudo refused on a dev Mac), or a
         restart has not come back within its hard deadline. */
      start: function (setting, serverId) {
        var action = SYSTEM_ACTIONS[setting];
        var self = this;
        var watch = { sentOk: 0, wentDown: false, over: false, misses: 0, polling: false };
        var startedAt = Date.now();  // reset when the command is actually sent (after any PIN prompt)
        this.waiting = setting;

        var finish = function (failText) {
          if (watch.over) return;
          watch.over = true;
          clearInterval(self._poll);
          self._poll = null;
          if (failText) { self.waiting = null; toast(failText); }
        };
        var back = function () { finish(null); leaveAdmin(null); };

        var url = "/api/change_setting?setting_name=" + encodeURIComponent(setting) + "&value=0";
        adminRequest(function () {
          startedAt = Date.now();
          return new Promise(function (resolve) {
            var timer = setTimeout(function () { resolve({ ok: false, status: 0, data: { error: "network" } }); },
              SYSTEM_COMMAND_TIMEOUT_MS);
            api(url).then(function (res) { clearTimeout(timer); resolve(res); });
          });
        }).then(function (res) {
            if (watch.over) return;
            if (res.ok) { watch.sentOk = Date.now(); return; }
            if (res.status === 0) {  // cut off mid-request or hanging: probably on its way
              watch.wentDown = true;
              watch.sentOk = Date.now();  // but keep the give-up timer in case the server is still up
              return;
            }
            if (res.data.error === "cancelled") { finish(null); self.waiting = null; return; }  // silent
            finish(action.fail);
          });

        this._poll = setInterval(function () {
          if (watch.over) return;
          if (action.deadlineMs && Date.now() - startedAt > action.deadlineMs) { finish(action.fail); return; }
          if (watch.polling) return;
          watch.polling = true;
          statusWithTimeout(SYSTEM_POLL_TIMEOUT_MS).then(function (res) {
            watch.polling = false;
            if (watch.over) return;
            if (!res.ok) {
              watch.misses += 1;
              // Shutdown keeps the message and keeps polling: if the same server answers again
              // after the give-up time, the shutdown did not happen.
              if (watch.misses >= SYSTEM_DOWN_AFTER) watch.wentDown = true;
              return;
            }
            watch.misses = 0;
            // Restarted: a new server_id. The same id (even after a blip) means it never
            // restarted or shut down: the give-up timer decides.
            if (res.data.server_id && res.data.server_id !== serverId) {
              if (setting !== "turnoff_rpi") back();
              return;
            }
            if (watch.sentOk && Date.now() - watch.sentOk > action.giveUpMs) finish(action.fail);
          });
        }, SYSTEM_POLL_MS);
      }
    };
  }

  // ------------------------------------------------------------ songs admin
  var SONG_GENRES_SHORT = {
    "Tradicional e infantil": "Infantil",
    "Clásica": "Clásica",
    "Navidad": "Navidad",
    "Misterio": "Misterio",
    "Dibujos y películas": "Películas",
    "Actualidad y pop": "Pop",
    "Sin clasificar": "Sin clasificar"
  };
  var UNCLASSIFIED = "Sin clasificar";
  var SONG_TITLE_MAX = 120;          // on-screen keyboard limit (the server accepts up to 200)
  var SONG_EDIT_FIELDS = ["title", "genre", "level", "hands", "section", "lesson"];

  /** Lower-case text without accents, so "fur elise" finds "Für Elise". */
  function foldText(text) {
    return String(text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }

  function repeatChar(ch, n) { return n > 0 ? new Array(n + 1).join(ch) : ""; }

  /** Add the display strings a row binds to, so 150+ rows only read plain properties. */
  function decorateSong(s) {
    s._key = foldText(s.title + " " + s.file + " " + (s.composer || ""));
    s._genre = SONG_GENRES_SHORT[s.genre] || s.genre;
    s._unclassified = s.genre === UNCLASSIFIED;
    s._starsOn = repeatChar("★", s.level || 0);
    s._starsOff = repeatChar("★", 5 - (s.level || 0));
    s._hands = s.hands === 1 ? "Una mano" : s.hands === 2 ? "Dos manos" : "";
    s._lesson = s.section === "curso" ? (s.lesson ? "Curso · Lección " + s.lesson : "Curso") : "";
    return s;
  }

  var SONG_GONE = "Esa canción ya no existe";

  function adminSongs(config) {
    // Non-reactive (like catalog.js): written on every scroll event, so kept out of Alpine's data.
    var scrollTop = 0;
    var scrollTimer = null;
    return {
      ready: false,
      state: "loading",   // loading | ready | error
      genres: config.genres || [],
      songs: [],
      visible: [],        // songs filtered by genre and query, refreshed by refresh()
      genre: null,
      query: "",
      edit: null,         // draft copy of the song in the edit sheet
      busy: false,
      init: function () { adminPageInit(this, this.load); },
      load: function () {
        var self = this;
        this.state = "loading";
        return adminGet("/touch/api/admin/songs").then(function (res) {
          if (!res.ok) {
            if (res.data.error === "cancelled") { window.location.href = "/touch"; return; }
            self.state = "error";
            return;
          }
          self.songs = (res.data.songs || []).map(decorateSong);
          self.refresh();
          self.state = "ready";
          self.$nextTick(function () { if (self.$refs.list) self.$refs.list.scrollTop = scrollTop; });
        });
      },
      refresh: function () {
        var q = foldText(this.query).trim();
        var genre = this.genre;
        this.visible = this.songs.filter(function (s) {
          return (!genre || s.genre === genre) && (!q || s._key.indexOf(q) >= 0);
        });
      },
      changed: function () {
        this.refresh();
        scrollTop = 0;
        if (this.$refs.list) this.$refs.list.scrollTop = 0;
      },
      rememberScroll: function (list) {
        // Every scroll event: touches no reactive data and does not resolve $refs.
        clearTimeout(scrollTimer);
        scrollTimer = setTimeout(function () { if (list) scrollTop = list.scrollTop; }, 150);
      },
      shortGenre: function (g) { return SONG_GENRES_SHORT[g] || g; },
      emptyText: function () {
        if (this.songs.length === 0) return "Aún no hay canciones. Súbelas desde el móvil o el ordenador.";
        return "Ninguna canción" + (this.query ? " con «" + this.query + "»" : "") +
          (this.genre ? " en «" + this.shortGenre(this.genre) + "»" : "") + ".";
      },
      setGenre: function (g) {
        if (this.genre === g) return;
        this.genre = g;
        this.changed();
      },
      search: function () {
        var self = this;
        requestText({ title: "Buscar canción", value: this.query, allowEmpty: true, max: 40 }).then(function (text) {
          if (text === null || text === undefined) return;
          self.query = text;
          self.changed();
        });
      },
      clearSearch: function () {
        this.query = "";
        this.changed();
      },
      find: function (file) {
        for (var i = 0; i < this.songs.length; i++) if (this.songs[i].file === file) return i;
        return -1;
      },
      /** Put the server's copy of a song in the list (replacing the old one) and refilter. */
      store: function (song) {
        var i = this.find(song.file);
        decorateSong(song);
        if (i >= 0) this.songs.splice(i, 1, song); else this.songs.push(song);
        this.refresh();
        return song;
      },

      // ---- edit sheet
      openEdit: function (s) {
        var draft = { file: s.file };
        SONG_EDIT_FIELDS.forEach(function (k) { draft[k] = s[k] === undefined ? null : s[k]; });
        this.edit = draft;
      },
      closeEdit: function () { if (!this.busy) this.edit = null; },
      editTitle: function () {
        var self = this;
        requestText({ title: "Título", value: this.edit.title, max: SONG_TITLE_MAX, symbols: true }).then(function (text) {
          if (text && self.edit) self.edit.title = text;
        });
      },
      setSection: function (section) {
        this.edit.section = section;
        if (section === "curso" && !this.edit.lesson) this.edit.lesson = 1;
      },
      stepLesson: function (delta) {
        var next = (this.edit.lesson || 0) + delta;
        if (next >= 1 && next <= 9999) this.edit.lesson = next;
      },
      save: function () {
        if (!this.edit || this.busy) return;
        var draft = this.edit;
        var i = this.find(draft.file);
        var old = i >= 0 ? this.songs[i] : {};
        var fields = {};
        SONG_EDIT_FIELDS.forEach(function (k) { if (draft[k] !== old[k]) fields[k] = draft[k]; });
        // Only the lesson of a course song matters; a repertoire song keeps whatever it had.
        if (draft.section !== "curso") delete fields.lesson;
        var self = this;
        if (Object.keys(fields).length === 0) { this.edit = null; return; }
        this.busy = true;
        adminCall("/touch/api/admin/songs/update", { song: draft.file, fields: fields }).then(function (res) {
          self.busy = false;
          if (res.ok) {
            self.store(res.data.song);
            self.edit = null;
            toast("Cambios guardados");
            return;
          }
          if (res.data.error === "cancelled") return;
          if (res.data.error === "not_found") { toast(SONG_GONE); self.edit = null; self.load(); return; }
          toast(errorText(res.data.error));
        });
      },

      // ---- delete
      remove: function (s) {
        var self = this;
        confirmAsk({
          title: "¿Borrar la canción?",
          text: "Se borrará “" + s.title + "” y las puntuaciones y favoritas de todos en esa canción. No se puede deshacer.",
          okLabel: "Borrar",
          danger: true
        }).then(function (yes) {
          if (!yes) return null;
          return adminCall("/touch/api/admin/songs/delete", { song: s.file });
        }).then(function (res) {
          if (!res) return;
          if (res.ok) {
            var i = self.find(s.file);
            if (i >= 0) self.songs.splice(i, 1);
            self.refresh();
            toast("Canción borrada");
            return;
          }
          if (res.data.error === "not_found") {
            toast(SONG_GONE);
            self.load();
            return;
          }
          if (res.data.error !== "cancelled") toast(errorText(res.data.error));
        });
      }
    };
  }

  // Keys (PIN pad and on-screen keyboard) light up when touched. A quick tap is too short for
  // :active to be seen, so .is-lit stays for at least KEY_LIT_MS and then CSS fades it out.
  var KEY_LIT_MS = 160;

  function keyLights(root) {
    var lit = [];  // { el, id (pointer), since }
    function turnOff(entry) {
      lit.splice(lit.indexOf(entry), 1);
      if (!lit.some(function (o) { return o.el === entry.el; })) entry.el.classList.remove("is-lit");
    }
    function release(e) {
      lit.forEach(function (entry) {
        if (entry.id !== e.pointerId || entry.released) return;
        entry.released = true;
        setTimeout(function () { turnOff(entry); }, Math.max(0, KEY_LIT_MS - (Date.now() - entry.since)));
      });
    }
    root.addEventListener("pointerdown", function (e) {
      var el = e.target && e.target.closest && e.target.closest(".pin-keys .btn, .kbd-row .btn");
      if (!el || el.disabled) return;
      el.classList.add("is-lit");
      lit.push({ el: el, id: e.pointerId, since: Date.now(), released: false });
    });
    root.addEventListener("pointerup", release);
    root.addEventListener("pointercancel", release);
  }

  if (typeof module !== "undefined") {
    module.exports = { swipeAxis: swipeAxis, keyLights: keyLights, KEY_LIT_MS: KEY_LIT_MS, adminUpload: adminUpload, SYMBOL_ROWS: SYMBOL_ROWS, onScreenKeyboard: onScreenKeyboard, keyAllowed: keyAllowed,
      MAX_NAME: MAX_NAME, updateHint: updateHint, updateWaitText: updateWaitText, adminSystem: adminSystem };
  }
  if (typeof window === "undefined") return;  // loaded by the node tests

  if (typeof document !== "undefined") keyLights(document);

  window.Touch = {
    api: api, adminCall: adminCall, adminGet: adminGet, ensureAdmin: ensureAdmin, requestPin: requestPin,
    requestText: requestText, confirmAsk: confirmAsk, toast: toast, errorText: errorText,
    toggleNoteNames: toggleNoteNames, changePinFlow: changePinFlow, adminUpload: adminUpload,
    adminPageInit: adminPageInit, lightColors: lightColors, adminText: adminText,
    adminRequest: adminRequest, foldText: foldText
  };
  window.pinPad = pinPad;
  window.onScreenKeyboard = onScreenKeyboard;
  window.confirmBox = confirmBox;
  window.toastBox = toastBox;
  window.pickerPage = pickerPage;
  window.profilePage = profilePage;
  window.adminUsers = adminUsers;
  window.adminHub = adminHub;
  window.openQr = openQr;
  window.qrBox = qrBox;
  window.adminColors = adminColors;
  window.adminSystem = adminSystem;
  window.adminLights = adminLights;
  window.adminSongs = adminSongs;
})();
