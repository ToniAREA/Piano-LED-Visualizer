/* Pure helpers for the admin lights page (touch.js adminLights); testable with `node --test tests/js/`. */
(function (root) {
  "use strict";

  var MIN_BRIGHTNESS = 10;
  var MAX_BRIGHTNESS = 100;

  function clampBrightness(n) { return Math.max(MIN_BRIGHTNESS, Math.min(MAX_BRIGHTNESS, n)); }

  /** Next brightness one step (±10) from the exact server value: lands on a multiple of 10. */
  function stepBrightness(current, delta) {
    var next = delta > 0 ? Math.floor(current / 10) * 10 + 10 : Math.ceil(current / 10) * 10 - 10;
    return clampBrightness(next);
  }

  /** Map /api/get_settings to the page state. hexes: palette as upper-case "RRGGBB" strings. */
  function preselect(settings, hexes) {
    var d = settings || {};
    var out = { brightness: 50, color: null, lightMode: null, backlight: 0 };
    var b = parseInt(d.brightness, 10);
    if (!isNaN(b)) out.brightness = clampBrightness(b);
    if (d.color_mode === "Rainbow") out.color = "rainbow";
    else if (d.color_mode === "Single" && typeof d.led_color === "string") {
      var hex = d.led_color.replace("#", "").toUpperCase();
      if (hexes.indexOf(hex) >= 0) out.color = hex;
    }
    if (d.light_mode === "Normal" || d.light_mode === "Fading") out.lightMode = d.light_mode;
    var bl = parseInt(d.backlight_brightness, 10);
    if (!isNaN(bl)) out.backlight = bl;
    return out;
  }

  /** One request at a time; values pushed while one is in flight collapse into the last one.
      send(value) -> Promise<boolean>; onFail() runs after a failure (queue dropped). */
  function serialSender(send, onFail) {
    var sending = false;
    var queued = null;
    function push(value) {
      if (sending) { queued = value; return; }
      sending = true;
      send(value).then(function (ok) {
        sending = false;
        if (!ok) { queued = null; if (onFail) onFail(); return; }
        var q = queued;
        queued = null;
        if (q !== null && q !== value) push(q);
      });
    }
    return { push: push };
  }

  var api = { stepBrightness: stepBrightness, preselect: preselect, serialSender: serialSender,
              MIN_BRIGHTNESS: MIN_BRIGHTNESS, MAX_BRIGHTNESS: MAX_BRIGHTNESS };
  root.PLVLights = api;
  if (typeof module !== "undefined") module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
