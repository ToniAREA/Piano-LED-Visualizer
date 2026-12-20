/* Touch practice screen (/touch/practica). Alpine.js 2 factory: practicePage(config).

   Phases: loading -> setup (the controls) -> playing -> setup ... ; error when the song
   cannot be loaded. On entry the engine loads the song (learning_load_song) and
   /touch/api/practice/state is polled until loading == 4; the per-user, per-song values
   then come from /api/get_learning_status.

   Every engine action goes through /api/change_setting with the setting names of the
   open list (admin_guard.OPEN_SETTINGS), serialized so taps apply in order.

   Playing: startPlaying() switches to the live view (createLive): the grand staff of
   staff.js scrolls under a fixed reading line, a canvas draws the hit effects, the
   mini-keyboard lights the next notes; at the natural end a summary with stars. The
   live view keeps its state in closures and writes the DOM directly; Alpine only sees
   the phase and the summary.

   Song titles only reach the page through Jinja autoescape or x-text, never innerHTML. */
(function () {
  "use strict";

  var POLL_MS = 250;
  var LIVE_POLL_MS = 100;        // practice/state while playing
  var LOAD_TIMEOUT_MS = 20000;   // loading stuck in 1-3 for longer than this -> error
  var STOP_TIMEOUT_MS = 5000;    // the engine thread must end within this after a stop
  var TEMPO_MIN = 10;
  var TEMPO_MAX = 200;
  var TEMPO_STEP = 10;

  function settingUrl(name, value) {
    var url = "/api/change_setting?setting_name=" + encodeURIComponent(name);
    if (value !== undefined) url += "&value=" + encodeURIComponent(String(value));
    return url;
  }

  /** Keep a tempo inside 10-200 % (no rounding: the engine may hold e.g. 75). */
  function clampTempo(v) {
    v = Math.round(Number(v));
    if (!isFinite(v)) v = 100;
    return Math.max(TEMPO_MIN, Math.min(TEMPO_MAX, v));
  }

  /** One step up or down, landing on a multiple of 10 (75 -> 80 / 70). */
  function stepTempo(v, dir) {
    var next = dir > 0 ? Math.floor(v / TEMPO_STEP) * TEMPO_STEP + TEMPO_STEP
                       : Math.ceil(v / TEMPO_STEP) * TEMPO_STEP - TEMPO_STEP;
    return clampTempo(next);
  }

  /** "2:35" for 155 s; "" when unknown. */
  function durationText(sec) {
    sec = Math.round(Number(sec) || 0);
    if (sec <= 0) return "";
    var s = sec % 60;
    return Math.floor(sec / 60) + ":" + (s < 10 ? "0" : "") + s;
  }

  /** "Toda la canción" or "Del 12 % al 80 %" for start/end percentages. */
  function rangeText(start, end) {
    start = Number(start) || 0;
    end = end === undefined || end === null ? 100 : Number(end);
    if (start <= 0 && end >= 100) return "Toda la canción";
    return "Del " + Math.round(start) + " % al " + Math.round(end) + " %";
  }

  // ------------------------------------------------------------ live sync (pure)
  // The engine (lib/learnmidi.py) counts a message in current_idx before sleeping
  // towards it, so while state.idx is k the message k - 1 is still to come and the notes
  // with i <= k - 2 have been lit. In mode 0 the engine then waits for the lit group.

  var GROUP_EPS = 0.03;     // seconds: notes this close start together
  var SMOOTH_MS = 120;      // time constant of the displayed position
  var JUMP_SEC = 2;         // beyond this the display jumps instead of gliding

  function forHand(note, hands) {
    return hands === 1 ? note.h === "R" : hands === 2 ? note.h === "L" : true;
  }

  /** Song position (s) now: pos advanced at tempo % since receivedAtMs. In mode 0 it stops
      at the first note with i >= idx and t > pos (the note the engine waits for). */
  function predictPos(state, nowMs, notes) {
    if (!state.running) return state.pos;
    var p = state.pos + Math.max(0, nowMs - state.receivedAtMs) / 1000 * state.tempo / 100;
    if (state.practice === 0 && notes) {
      var limit = null, limitI = Infinity;
      for (var k = 0; k < notes.length; k++) {
        var n = notes[k];
        if (n.i >= state.idx && n.t > state.pos && n.i < limitI) { limit = n.t; limitI = n.i; }
      }
      if (limit !== null && p > limit) p = limit;
    }
    return p;
  }

  /** Exponential approach (120 ms); jumps when more than 2 s away. */
  function smooth(displayed, target, dtMs) {
    if (!isFinite(displayed) || Math.abs(target - displayed) > JUMP_SEC) return target;
    return displayed + (target - displayed) * (1 - Math.exp(-Math.max(0, dtMs) / SMOOTH_MS));
  }

  /** ScoreManager gives up to 200 points a note (before the combo multiplier). */
  function judgeHit(scoreDelta) {
    if (scoreDelta >= 180) return "perfect";
    if (scoreDelta > 0) return "almost";
    return null;
  }

  function stars(hits, misses) {
    var total = hits + misses;
    if (total <= 0) return 1;
    var acc = hits / total;
    return acc >= 0.95 ? 3 : acc >= 0.8 ? 2 : 1;
  }

  /** The notes of the hand(s) that start the next onset group from idx (same t ± 30 ms). */
  function nextGroup(notes, idx, hands) {
    var t0 = Infinity, k, n;
    for (k = 0; k < notes.length; k++) {
      n = notes[k];
      if (n.i >= idx && forHand(n, hands) && n.t < t0) t0 = n.t;
    }
    var group = [];
    if (t0 === Infinity) return group;
    for (k = 0; k < notes.length; k++) {
      n = notes[k];
      if (n.i >= idx && forHand(n, hands) && n.t <= t0 + GROUP_EPS) group.push(n);
    }
    return group;
  }

  function expectedKeys(notes, idx, hands) {
    var keys = new Set();
    nextGroup(notes, idx, hands).forEach(function (n) { keys.add(n.n); });
    return keys;
  }

  /** Where the engine is, from state.idx: {idx, lo, hi, done}.
      idx: first note of the group to play next (for expectedKeys and the halo);
      lo / hi: the song time is at least lo and must not pass hi yet;
      done: notes with i <= done are behind the reading line.
      Notes before fromIdx (the start of the section) are never lit in this run. */
  function engineCursor(notes, engineIdx, practice, hands, fromIdx) {
    var lit = engineIdx - 2, k, n, lo0 = fromIdx || 0;
    if (practice === 0) {
      var last = null;
      for (k = 0; k < notes.length; k++) {
        n = notes[k];
        if (n.i <= lit && n.i >= lo0 && forHand(n, hands) && (!last || n.t > last.t)) last = n;
      }
      if (last) {
        // The lit group the engine waits for sits on the line; the strip waits there.
        var onset = last.t, first = last.i;
        for (k = 0; k < notes.length; k++) {
          n = notes[k];
          if (n.i <= lit && n.i >= lo0 && forHand(n, hands) && n.t >= last.t - GROUP_EPS) {
            if (n.t < onset) onset = n.t;
            if (n.i < first) first = n.i;
          }
        }
        var prev = -Infinity;
        for (k = 0; k < notes.length; k++) {
          n = notes[k];
          if (n.i >= lo0 && forHand(n, hands) && n.t < onset - 1e-6 && n.t > prev) prev = n.t;
        }
        return { idx: first, lo: prev, hi: onset, done: first - 1 };
      }
    }
    var lo = -Infinity, hi = Infinity, nextI = Infinity;
    var from = Math.max(lo0, engineIdx - 1);
    for (k = 0; k < notes.length; k++) {
      n = notes[k];
      if (practice !== 0 && n.i <= lit && n.i >= lo0 && n.t > lo) lo = n.t;
      if (n.i >= from && (practice !== 0 || forHand(n, hands)) && n.i < nextI) { nextI = n.i; hi = n.t; }
    }
    return { idx: nextI !== Infinity ? nextI : from, lo: lo, hi: hi, done: lit };
  }

  /** New anchor for predictPos after a poll: keeps the clock unless the engine is ahead
      (lo), the clock reached a note still to come (hi), or the tempo changed. */
  function retarget(anchor, cur, tempo, nowMs, notes) {
    var p = predictPos(anchor, nowMs, notes);
    if (p > anchor.hi) p = anchor.hi;
    var pos = Math.min(Math.max(p, cur.lo), cur.hi);
    var moving = pos < cur.hi - 1e-9;
    if (pos === p && tempo === anchor.tempo && moving === anchor.running &&
        cur.idx === anchor.idx && cur.hi === anchor.hi) return anchor;
    return { pos: pos, receivedAtMs: nowMs, tempo: tempo, practice: anchor.practice,
      running: moving, idx: cur.idx, hi: cur.hi };
  }

  var KEY_LO = 21, KEY_HI = 108, WHITE_MIN_PX = 9;
  function isBlack(n) { return [1, 3, 6, 8, 10].indexOf(((n % 12) + 12) % 12) >= 0; }
  function whiteCount(lo, hi) {
    var c = 0;
    for (var n = lo; n <= hi; n++) if (!isBlack(n)) c++;
    return c;
  }

  /** Keys of the mini-keyboard: all 88 when their white keys get >= 9 px, else the
      song's range (at least two octaves) from a Do to a Si. */
  function keyboardRange(width, songLo, songHi) {
    if (width / whiteCount(KEY_LO, KEY_HI) >= WHITE_MIN_PX) return { lo: KEY_LO, hi: KEY_HI };
    var lo = Math.max(KEY_LO, Math.min(songLo, songHi)), hi = Math.min(KEY_HI, Math.max(songLo, songHi));
    while (hi - lo < 23) {
      if (lo > KEY_LO) lo--;
      if (hi - lo < 23 && hi < KEY_HI) hi++;
    }
    while (lo > KEY_LO && lo % 12 !== 0) lo--;          // down to a Do
    while (hi < KEY_HI && hi % 12 !== 11) hi++;         // up to a Si
    return { lo: lo, hi: hi };
  }

  /** Points of one hit note: ScoreManager adds 200 × multiplier × timing, and the
      multiplier comes from the combo before the hit (1 below 10, 2 below 20 ... 5). */
  function perNoteScore(scoreDelta, comboBefore, comboAfter) {
    var hits = Math.max(1, comboAfter - comboBefore);
    var mult = Math.min(5, 1 + Math.floor(Math.max(0, comboBefore) / 10));
    return scoreDelta / hits / mult;
  }

  // ------------------------------------------------------------- live view (DOM)
  // Everything here runs outside Alpine: closure state, direct DOM writes, and per
  // frame only the strip's transform and the effects canvas.

  var MAX_PARTICLES = 60;
  var BURST = 12;
  var PARTICLE_MS = 400;
  var FLASH_MS = 260;
  var JUDGE_MS = 600;
  var STALE_MS = 1600;       // the engine sleeps 1 s before it resets current_idx
  var ENGINE_LEAD_SEC = 1;   // ... and before the first note

  function rgb(c, alpha) {
    if (!Array.isArray(c) || c.length !== 3) return alpha === undefined ? "#e6e6e6" : "rgba(230,230,230," + alpha + ")";
    return alpha === undefined ? "rgb(" + c.join(",") + ")" : "rgba(" + c.join(",") + "," + alpha + ")";
  }

  /** Canvas overlay: flash on the reading line, particles and the «¡Perfecto!» text. */
  function createFx(canvas, theme) {
    var ctx = canvas.getContext("2d");
    var parts = [], flashes = [], texts = [], dirty = false, w = 0, h = 0;

    function resize() {
      var dpr = window.devicePixelRatio || 1;
      w = canvas.clientWidth;
      h = canvas.clientHeight;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.lineJoin = "round";
    }

    function burst(x, ys, color, count, now) {
      for (var k = 0; k < count; k++) {
        if (parts.length >= MAX_PARTICLES) parts.shift();
        var a = Math.PI * 2 * (k / count) + Math.random() * 0.6;
        var v = 90 + Math.random() * 170;
        parts.push({ x: x, y: ys[k % ys.length], vx: Math.cos(a) * v + 40, vy: Math.sin(a) * v - 60,
          r: 2 + Math.random() * 2.5, born: now, color: color });
      }
    }

    function flash(x, color, now) { flashes.push({ x: x, color: color, born: now }); }
    function say(text, color, x, now) { texts.length = 0; texts.push({ text: text, color: color, x: x, born: now }); }
    function clear() { parts.length = 0; flashes.length = 0; texts.length = 0; ctx.clearRect(0, 0, w, h); dirty = false; }

    function draw(now) {
      if (!parts.length && !flashes.length && !texts.length) {
        if (dirty) { ctx.clearRect(0, 0, w, h); dirty = false; }
        return;
      }
      ctx.clearRect(0, 0, w, h);
      dirty = true;
      var k, age, f;
      for (k = flashes.length - 1; k >= 0; k--) {
        f = flashes[k];
        age = now - f.born;
        if (age > FLASH_MS) { flashes.splice(k, 1); continue; }
        ctx.globalAlpha = 0.55 * (1 - age / FLASH_MS);
        ctx.fillStyle = f.color;
        var half = 10 + 22 * (age / FLASH_MS);
        ctx.fillRect(f.x - half, 0, 2 * half, h);
      }
      for (k = parts.length - 1; k >= 0; k--) {
        var p = parts[k];
        age = now - p.born;
        if (age > PARTICLE_MS) { parts.splice(k, 1); continue; }
        var s = age / 1000;
        ctx.globalAlpha = 1 - age / PARTICLE_MS;
        ctx.fillStyle = p.color;
        ctx.beginPath();
        ctx.arc(p.x + p.vx * s, p.y + p.vy * s + 260 * s * s, p.r * (1 - 0.5 * age / PARTICLE_MS), 0, 6.2832);
        ctx.fill();
      }
      for (k = texts.length - 1; k >= 0; k--) {
        var t = texts[k];
        age = now - t.born;
        if (age > JUDGE_MS) { texts.splice(k, 1); continue; }
        var pop = age < 140 ? 0.6 + 0.55 * (age / 140) : age < 220 ? 1.15 - 0.15 * ((age - 140) / 80) : 1;
        ctx.globalAlpha = age > JUDGE_MS - 200 ? (JUDGE_MS - age) / 200 : 1;
        ctx.font = "900 " + Math.round(30 * pop) + "px system-ui, 'DejaVu Sans', sans-serif";
        var y = 34 - age / 40;
        ctx.lineWidth = 6;
        ctx.strokeStyle = theme.bg;
        ctx.strokeText(t.text, t.x, y);
        ctx.fillStyle = t.color;
        ctx.fillText(t.text, t.x, y);
      }
      ctx.globalAlpha = 1;
    }

    return { resize: resize, burst: burst, flash: flash, say: say, draw: draw, clear: clear };
  }

  /** 88-key (or zoomed) keyboard; returns Map<midi, element>. */
  function buildKeys(container, range) {
    while (container.firstChild) container.removeChild(container.firstChild);
    var whites = whiteCount(range.lo, range.hi);
    var unit = 100 / whites, x = 0;
    var map = new Map(), blacks = document.createDocumentFragment(), frag = document.createDocumentFragment();
    for (var n = range.lo; n <= range.hi; n++) {
      var key = document.createElement("div");
      if (isBlack(n)) {
        key.className = "pk pk-black";
        key.style.left = (x * unit - unit * 0.31) + "%";
        key.style.width = (unit * 0.62) + "%";
        blacks.appendChild(key);
      } else {
        key.className = "pk pk-white" + (n === 60 ? " pk-c4" : "");
        key.style.left = (x * unit) + "%";
        key.style.width = unit + "%";
        frag.appendChild(key);
        x++;
      }
      map.set(n, key);
    }
    frag.appendChild(blacks);
    container.appendChild(frag);
    return map;
  }

  /** The live staff, keyboard and effects of one song. refs: clefs, staffView, fx, keys,
      progress, score, combo. opts: noteNames, handColors {R, L}. */
  function createLive(refs, song, opts) {
    var S = window.PLVStaff;
    var notes = song.notes.slice().sort(function (a, b) { return a.i - b.i; });
    var L = null, strip = null, noteEls = null, items = new Map();
    var lineX = 104, built = "";
    var displayed = 0, lastShift = null, anchor = null, cap = 0, rafId = 0, lastFrame = 0;
    var practice = 0, hands = 0, future = false, startIdx = 0, endIdx = 0;
    var staleIdx = -1, beganAt = 0, synced = false;
    var cursor = null, donePtr = 0, classed = [], nextEls = [];
    var lastScore = 0, lastCombo = 0, mistakesSeen = 0, markers = [];
    var keyEls = new Map(), litKeys = [], lastProgress = -1, shownCombo = -1;
    var frames = { n: 0, sum: 0, worst: 0, list: [] };
    var dragging = null, reviewing = false;
    var theme = {}, fx = null, colors = { R: rgb(opts.handColors.R), L: rgb(opts.handColors.L) };

    function readTheme() {
      var cs = getComputedStyle(refs.staffView);
      ["bg", "text", "accent", "text-muted"].forEach(function (v) {
        theme[v.replace("-m", "M")] = cs.getPropertyValue("--" + v).trim() || "#fff";
      });
    }

    /** Build (once per names / size) the strip, the clef panel and the keyboard. */
    function prepare(noteNames) {
      opts.noteNames = !!noteNames;
      var h = refs.staffView.clientHeight;
      var key = opts.noteNames + ":" + h + ":" + refs.keys.clientWidth;
      readTheme();
      if (!fx) fx = createFx(refs.fx, theme);
      fx.resize();
      var readline = refs.staffView.querySelector(".staff-readline");
      lineX = readline ? readline.offsetLeft + readline.offsetWidth / 2 : 104;
      if (key === built) return;
      built = key;
      var sp = Math.max(8, Math.min(14, Math.floor(h / 24)));
      L = S.layout(song.notes, Object.assign({}, song, { sp: sp }));
      items.clear();
      L.items.forEach(function (it) { items.set(it.i, it); });
      var top = Math.max(0, Math.round((h - L.height) / 2));
      if (!strip) {
        strip = document.createElement("div");
        refs.staffView.insertBefore(strip, refs.staffView.firstChild);
      }
      noteEls = S.buildStrip(strip, L, { names: opts.noteNames, handColors: opts.handColors }).noteEls;
      strip.style.top = top + "px";
      markers = [];
      classed = [];
      nextEls = [];
      var svg = S.buildClefs(refs.clefs, L, 96);
      svg.style.marginTop = top + "px";
      refs.clefs.style.width = Math.max(96, svg.getAttribute("width")) + "px";
      var lo = Infinity, hi = -Infinity;
      notes.forEach(function (n) { lo = Math.min(lo, n.n); hi = Math.max(hi, n.n); });
      if (lo === Infinity) { lo = 48; hi = 72; }
      keyEls = buildKeys(refs.keys, keyboardRange(refs.keys.clientWidth, lo, hi));
      litKeys = [];
      lastShift = null;
    }

    function headY(i) { var it = items.get(i); return it ? it.y + (parseFloat(strip.style.top) || 0) : 0; }
    function fxX() { return refs.staffView.offsetLeft + lineX; }
    function xOf(t) { return L.leadIn + t * L.pxPerSec; }

    function place(pos) {
      var shift = Math.round((xOf(pos) - lineX) * 10) / 10;
      if (shift === lastShift) return;
      lastShift = shift;
      strip.style.transform = "translate3d(" + (-shift) + "px,0,0)";
    }

    function setAnchor(a) {
      anchor = a;
      // predictPos's mode-0 limit only depends on the anchor: computed once here.
      cap = Math.min(a.hi, predictPos(a, Infinity, notes));
    }

    function frame(now) {
      rafId = requestAnimationFrame(frame);
      if (lastFrame) {
        var dt = now - lastFrame;
        frames.n++; frames.sum += dt; frames.worst = Math.max(frames.worst, dt);
        if (frames.list.length < 3600) frames.list.push(dt);
        var target = anchor.running
          ? Math.min(cap, anchor.pos + Math.max(0, now - anchor.receivedAtMs) / 1000 * anchor.tempo / 100)
          : anchor.pos;
        displayed = smooth(displayed, target, dt);
        place(displayed);
      }
      lastFrame = now;
      fx.draw(now);
    }

    // ---- classes, keys and markers: only when the engine position changes
    function clearMarks() {
      classed.forEach(function (e) { e.classList.remove("ok", "past"); });
      classed = [];
      donePtr = 0;
      while (donePtr < notes.length && notes[donePtr].i < startIdx) donePtr++;   // not in the section
      markers.forEach(function (m) { if (m.parentNode) m.parentNode.removeChild(m); });
      markers = [];
    }

    function markDone(done) {
      while (donePtr < notes.length && notes[donePtr].i <= done) {
        var n = notes[donePtr++];
        var cls = practice === 0 && forHand(n, hands) ? "ok" : "past";
        (noteEls.get(n.i) || []).forEach(function (e) { e.classList.add(cls); classed.push(e); });
      }
    }

    function lightKeys(group) {
      litKeys.forEach(function (e) { e.classList.remove("lit", "soon"); e.style.background = ""; });
      litKeys = [];
      nextEls.forEach(function (e) { e.classList.remove("next"); });
      nextEls = [];
      group.forEach(function (n) {
        (noteEls.get(n.i) || []).forEach(function (e) { e.classList.add("next"); nextEls.push(e); });
        var key = keyEls.get(n.n);
        if (!key) return;
        key.classList.add("lit");
        key.style.background = n.h === "R" || n.h === "L" ? colors[n.h] : theme.text;
        litKeys.push(key);
      });
      if (!future || !group.length) return;
      var t0 = group[0].t, after = Infinity;
      notes.forEach(function (n) {
        if (n.t > t0 + GROUP_EPS && forHand(n, hands) && n.i < after) after = n.i;
      });
      nextGroup(notes, after, hands).forEach(function (n) {
        var key = keyEls.get(n.n);
        if (!key || key.classList.contains("lit")) return;
        key.classList.add("soon");
        key.style.background = rgb(n.h === "R" || n.h === "L" ? opts.handColors[n.h] : null, 0.4);
        litKeys.push(key);
      });
    }

    function addMarker(t) {
      var m = document.createElement("div");
      m.className = "miss-x";
      m.textContent = "✕";
      m.style.left = xOf(t) + "px";
      m.style.top = (L.height / 2) + "px";
      strip.appendChild(m);
      markers.push(m);
    }

    function setCursor(cur) {
      if (cursor && cur.done < cursor.done - 1) clearMarks();   // the loop started again
      markDone(cur.done);
      if (!cursor || cur.idx !== cursor.idx) lightKeys(nextGroup(notes, cur.idx, hands));
      cursor = cur;
    }

    function hitEffects(st, now) {
      var delta = st.score - lastScore;
      if (delta > 0 && cursor) {
        var kind = judgeHit(perNoteScore(delta, lastCombo, st.combo));
        // The group that was waiting on the line is the one just played.
        var group = nextGroup(notes, cursor.idx, hands);
        var ys = group.length ? group.map(function (n) { return headY(n.i); }) : [L.height / 2];
        var color = group.length && (group[0].h === "R" || group[0].h === "L") ? colors[group[0].h] : theme.accent;
        var x = fxX();
        fx.flash(x, kind === "perfect" ? theme.accent : color, now);
        fx.burst(x, ys, color, BURST, now);
        if (kind) fx.say(kind === "perfect" ? "¡Perfecto!" : "¡Casi!", kind === "perfect" ? theme.accent : theme.text,
          Math.min(x + 90, refs.fx.clientWidth - 90), now);
      }
      if (st.score !== lastScore) refs.score.textContent = formatScore(st.score);
      lastScore = st.score;
      lastCombo = st.combo;
      var combo = st.combo >= 5 ? st.combo : 0;
      if (combo !== shownCombo) {
        refs.combo.textContent = combo ? "Combo " + combo + (st.multiplier > 1 ? " ×" + st.multiplier : "") : "";
        refs.combo.classList.toggle("on", combo > 0);
        if (combo > shownCombo && combo > 0) {
          refs.combo.classList.remove("pop");
          void refs.combo.offsetWidth;   // restart the animation (on combo change only)
          refs.combo.classList.add("pop");
        }
        shownCombo = combo;
      }
    }

    function mistakeMarks(st, now) {
      var list = st.mistakes || [];
      if (list.length < mistakesSeen) mistakesSeen = list.length;
      if (list.length > mistakesSeen && cursor) {
        // The engine times mistakes on its own clock; on the strip they go on the note
        // that was waited for.
        var t = isFinite(cursor.hi) ? cursor.hi : displayed;
        for (var k = mistakesSeen; k < list.length; k++) addMarker(t);
        fx.flash(fxX(), "#ff4d5e", now);
      }
      mistakesSeen = list.length;
    }

    function progress(st) {
      var span = Math.max(1, endIdx - startIdx);
      var p = Math.max(0, Math.min(1, ((st.idx || 0) - startIdx) / span));
      if (Math.abs(p - lastProgress) < 0.002) return;
      lastProgress = p;
      refs.progress.style.transform = "scaleX(" + p.toFixed(3) + ")";
    }

    return {
      prepare: prepare,

      /** Start following the engine. before: the state read just before start (its idx
          is stale until the engine resets it). settings: practice, hands, tempo, future. */
      begin: function (before, settings) {
        cancelAnimationFrame(rafId);
        reviewing = false;
        practice = settings.practice;
        hands = settings.hands;
        future = !!settings.future;
        startIdx = before.start_idx || 0;
        endIdx = before.end_idx || 0;
        staleIdx = before.idx;
        beganAt = performance.now();
        synced = false;
        cursor = null;
        clearMarks();
        lightKeys([]);
        lastScore = 0; lastCombo = 0; mistakesSeen = 0; shownCombo = -1; lastProgress = -1;
        refs.score.textContent = "0";
        refs.combo.textContent = "";
        refs.combo.classList.remove("on", "pop");
        refs.progress.style.transform = "scaleX(0)";
        fx.clear();
        frames = { n: 0, sum: 0, worst: 0, list: [] };
        var first = nextGroup(notes, startIdx, practice === 0 ? hands : 0)[0] || { i: startIdx, t: 0 };
        var startT = first.t;
        var tempo = settings.tempo || 100;
        setAnchor({ pos: startT - ENGINE_LEAD_SEC * tempo / 100, receivedAtMs: beganAt, tempo: tempo,
          practice: practice, running: true, idx: first.i, hi: startT });
        displayed = anchor.pos;
        lastShift = null;
        place(displayed);
        lightKeys(nextGroup(notes, first.i, hands));
        lastFrame = 0;
        rafId = requestAnimationFrame(frame);
      },

      update: function (st) {
        var now = performance.now();
        if (!synced) {
          if (st.idx === staleIdx && now - beganAt < STALE_MS) return;
          synced = true;
        }
        if (typeof st.hands === "number") hands = st.hands;
        hitEffects(st, now);
        var cur = engineCursor(notes, st.idx, practice, hands, startIdx);
        mistakeMarks(st, now);
        setAnchor(retarget(anchor, cur, st.tempo || 100, now, notes));
        setCursor(cur);
        progress(st);
      },

      /** The song ended: the waited group was played. */
      finish: function () {
        if (cursor && practice === 0) {
        var last = cursor.done;
        nextGroup(notes, cursor.idx, hands).forEach(function (n) { last = Math.max(last, n.i); });
        markDone(last);
      }
        this.halt();
      },

      halt: function () {
        cancelAnimationFrame(rafId);
        rafId = 0;
        if (fx) fx.clear();
        lightKeys([]);
      },

      /** «Ver mis fallos»: the strip from the start of the section, dragged by hand. */
      review: function () {
        reviewing = true;
        var first = nextGroup(notes, startIdx, 0)[0];
        displayed = (first ? first.t : 0) - 0.4;
        lastShift = null;
        place(displayed);
      },

      drag: function (type, x) {
        if (!reviewing || !L) return;
        if (type === "down") { dragging = x; return; }
        if (type === "up") { dragging = null; return; }
        if (dragging === null) return;
        var end = (L.width - 2 * L.leadIn) / L.pxPerSec;
        displayed = Math.max(-1, Math.min(end, displayed - (x - dragging) / L.pxPerSec));
        dragging = x;
        place(displayed);
      },

      stats: function () {
        var sorted = frames.list.slice().sort(function (a, b) { return b - a; });
        return { frames: frames.n, meanFps: frames.n ? 1000 / (frames.sum / frames.n) : 0,
          p5Fps: sorted.length ? 1000 / sorted[Math.floor(sorted.length * 0.05)] : 0,
          worstMs: frames.worst };
      },

      /** Notes the player had to play in the section (mode 0 hits when it ends). */
      sectionNotes: function () {
        var end = endIdx > startIdx ? endIdx : Infinity;
        return notes.filter(function (n) { return n.i >= startIdx && n.i < end && forHand(n, hands); }).length;
      },
    };
  }

  function formatScore(v) { return String(v).replace(/\B(?=(\d{3})+(?!\d))/g, "."); }

  function practicePage(config) {
    var T = window.Touch;
    // Non-reactive: polled values and timers stay out of Alpine's data (Alpine 2
    // re-evaluates every binding of the component on any data change).
    var running = false;        // the engine is playing this song (last known)
    var song = null;            // /touch/api/song_notes payload
    var live = null;            // createLive() for song: strip, keyboard and effects
    var lastState = null;       // last practice/state while playing
    var best = 0;               // the profile's best score for this song, before playing
    var stopRequested = false;  // ■ Parar or leaving: no summary
    var pollTimer = null;
    var queue = Promise.resolve();
    var loadStarted = 0;
    var seenRunning = false;
    var idleTimer = null;

    return {
      phase: "loading",         // loading | error | setup | playing | summary | review
      errorDetail: "",
      hands: 0,                 // 0 Ambas, 1 Derecha, 2 Izquierda
      practice: 0,              // 0 Esperar mis notas, 1 Seguir el ritmo, 2 Escuchar
      tempo: 100,
      loop: false,
      wrongNotes: true,
      futureNotes: false,
      noteNames: config.noteNames !== false,
      startPoint: 0,
      endPoint: 100,
      hasPlayed: false,         // "Marcar inicio / fin" need a position in the song
      moreOpen: false,
      starting: false,
      stopping: false,          // after a stop, until the engine thread has ended
      lengthText: "",           // song length, "2:35"
      score: 0,
      staffError: false,        // song_notes failed: the engine still plays, without staff
      // summary (set once when the song ends)
      sumStars: 0,
      sumScore: 0,
      sumHits: 0,
      sumMisses: 0,
      sumRecord: false,
      sumWaited: false,         // mode 0: hits and misses mean something

      // ------------------------------------------------------------ start-up
      init: function () {
        var self = this;
        window.addEventListener("pagehide", function () { self.stopIfRunning(); });
        window.addEventListener("pageshow", function (e) {
          if (e.persisted) window.location.reload();  // back/forward cache: state is stale
        });
        this.load();
      },

      load: function () {
        var self = this;
        this.phase = "loading";
        this.errorDetail = "";
        loadStarted = Date.now();
        T.api(config.notesUrl + "?song=" + encodeURIComponent(config.song)).then(function (res) {
          if (!res.ok) return;  // not fatal for the controls; Task 6 shows the staff error
          song = res.data;
          self.lengthText = durationText(song.duration);
        });
        // A reload mid-song must not leave the engine playing behind the controls
        // (idempotent when nothing plays).
        this.setting("stop_learning_song");
        this.setting("learning_load_song", config.song).then(function (res) {
          if (!res.ok) { self.fail(T.errorText(res.data.error)); return; }
          self.pollLoading();
        });
      },

      pollLoading: function () {
        var self = this;
        clearTimeout(pollTimer);
        T.api(config.stateUrl).then(function (res) {
          if (self.phase !== "loading") return;
          var st = res.data || {};
          var ours = res.ok && st.song === config.song;
          if (ours && st.loading === 4 && !st.busy) { running = false; self.loaded(); return; }
          if (ours && st.loading === 5) { self.fail(""); return; }
          if (Date.now() - loadStarted > LOAD_TIMEOUT_MS) {
            self.fail(res.ok ? "Ha tardado demasiado." : T.errorText("network"));
            return;
          }
          pollTimer = setTimeout(function () { self.pollLoading(); }, POLL_MS);
        });
      },

      loaded: function () {
        var self = this;
        this.refreshStatus().then(function () { self.phase = "setup"; });
      },

      /** Per-user, per-song values (the server reads them from the profile database). */
      refreshStatus: function () {
        var self = this;
        return T.api("/api/get_learning_status").then(function (res) {
          if (!res.ok) return;
          var s = res.data;
          self.hands = [0, 1, 2].indexOf(s.hands) >= 0 ? s.hands : 0;
          self.practice = [0, 1, 2].indexOf(s.practice) >= 0 ? s.practice : 0;
          self.tempo = clampTempo(s.set_tempo);
          self.loop = !!Number(s.is_loop_active);
          self.wrongNotes = !!Number(s.show_wrong_notes);
          self.futureNotes = !!Number(s.show_future_notes);
          self.startPoint = Number(s.start_point) || 0;
          self.endPoint = s.end_point === undefined ? 100 : Number(s.end_point);
        });
      },

      fail: function (detail) {
        clearTimeout(pollTimer);
        this.errorDetail = detail || "";
        this.phase = "error";
      },

      // ------------------------------------------------------------- engine
      /** GET /api/change_setting, one at a time and in order. Resolves {ok, data}. */
      setting: function (name, value) {
        var url = settingUrl(name, value);
        queue = queue.then(function () { return T.api(url); });
        return queue;
      },

      /** Change a value now and in the engine; put it back if the engine refuses. */
      change: function (field, value, name, sent) {
        var self = this;
        var previous = this[field];
        if (previous === value) return Promise.resolve();
        this[field] = value;
        return this.setting(name, sent === undefined ? value : sent).then(function (res) {
          if (res.ok) return;
          self[field] = previous;
          T.toast(T.errorText(res.data.error));
        });
      },

      stopIfRunning: function () {
        if (!running && this.phase !== "playing") return;
        running = false;
        // keepalive: still delivered when the page is going away (pagehide, links).
        try {
          fetch(settingUrl("stop_learning_song"), { credentials: "same-origin", keepalive: true });
        } catch (e) { /* page unloading */ }
      },

      // ------------------------------------------------------------ controls
      setHands: function (v) { this.change("hands", v, "change_hands"); },
      setPractice: function (v) { this.change("practice", v, "change_practice"); },
      tempoBy: function (delta) {
        var next = stepTempo(this.tempo, delta);
        this.change("tempo", next, "change_tempo");
      },
      canSlower: function () { return this.tempo > TEMPO_MIN; },
      canFaster: function () { return this.tempo < TEMPO_MAX; },
      toggleLoop: function () {
        var want = !this.loop;
        this.change("loop", want, "change_learning_loop", want ? "true" : "false");
      },
      toggleWrongNotes: function () {
        var want = !this.wrongNotes;
        this.change("wrongNotes", want, "change_wrong_notes", want ? 1 : 0);
      },
      toggleFutureNotes: function () {
        var want = !this.futureNotes;
        this.change("futureNotes", want, "change_future_notes", want ? 1 : 0);
      },
      toggleNoteNames: function () { T.toggleNoteNames(this); },

      rangeText: function () { return rangeText(this.startPoint, this.endPoint); },
      isWholeSong: function () { return this.startPoint <= 0 && this.endPoint >= 100; },
      markStart: function () {
        if (this.hasPlayed) this.marked(this.setting("set_current_time_as_start_point"), "Inicio marcado");
      },
      markEnd: function () {
        if (this.hasPlayed) this.marked(this.setting("set_current_time_as_end_point"), "Fin marcado");
      },
      marked: function (request, done) {
        var self = this;
        request.then(function (res) {
          if (!res.ok) { T.toast(T.errorText(res.data.error)); return; }
          return self.refreshStatus().then(function () { T.toast(done + ": " + self.rangeText().toLowerCase() + "."); });
        });
      },
      wholeSong: function () {
        var self = this;
        if (this.isWholeSong()) return;
        var first = this.setting("learning_start_point", 0);
        this.setting("learning_end_point", 100).then(function (second) {
          return first.then(function (res) {
            var failed = !res.ok ? res : !second.ok ? second : null;
            if (failed) T.toast(T.errorText(failed.data.error));  // one toast for both
            return self.refreshStatus();
          });
        });
      },

      // ------------------------------------------------------------- playing
      start: function () {
        var self = this;
        if (this.starting || this.stopping || this.phase !== "setup") return;
        this.starting = true;
        // Never start while an old engine thread is alive: it would play next to the new one.
        T.api(config.stateUrl).then(function (st) {
          if (!st.ok || st.data.busy) {
            self.starting = false;
            if (st.ok) self.waitIdle(); else T.toast(T.errorText("network"));
            return null;
          }
          return self.setting("start_learning_song").then(function (res) {
            self.starting = false;
            if (!res.ok) { T.toast(T.errorText(res.data.error)); return; }
            self.startPlaying(st.data);
          });
        });
      },

      /** Switch to the live view: the staff scrolls with the engine (polled every 100 ms,
          interpolated per frame), the keyboard lights the next notes, hits flash.
          before: the practice/state read just before start_learning_song. */
      startPlaying: function (before) {
        var self = this;
        running = true;
        seenRunning = false;
        stopRequested = false;
        lastState = null;
        this.hasPlayed = true;
        this.score = 0;
        this.phase = "playing";
        T.api("/touch/api/songs").then(function (res) {
          var mine = res.ok && (res.data.songs || []).filter(function (x) { return x.file === config.song; })[0];
          best = mine && mine.best ? Number(mine.best) || 0 : 0;
        });
        // After Alpine has shown the section, so the places have their size.
        requestAnimationFrame(function () {
          if (self.phase !== "playing") return;
          if (!live) {
            self.staffError = !song;
            live = createLive(self.liveRefs(), song || { notes: [], bars: [], duration: 0 },
              { noteNames: self.noteNames, handColors: before.hand_colors || {} });
          }
          live.prepare(self.noteNames);
          live.begin(before, { practice: self.practice, hands: self.hands, tempo: self.tempo,
            future: self.futureNotes });
          self.pollPlaying();
        });
      },

      liveRefs: function () {
        var r = this.$refs;
        return { clefs: r.clefs, staffView: r.staffView, fx: r.fx, keys: r.keys,
          progress: r.progress, score: r.liveScore, combo: r.combo };
      },

      pollPlaying: function () {
        var self = this;
        clearTimeout(pollTimer);
        T.api(config.stateUrl).then(function (res) {
          if (self.phase !== "playing") return;
          if (res.ok) {
            var st = res.data;
            lastState = st;
            live.update(st);
            if (st.running) seenRunning = true;
            running = !!st.running;
            // The engine stops at the end of the song (without loop), or from elsewhere
            // (another screen, an error): then back to the controls without a summary.
            if (seenRunning && !st.running) {
              if ((st.idx || 0) >= (st.end_idx || 0) - 3) { self.finished(st); return; }
              T.toast("La canción se ha parado.");
              self.stopPlaying();
              return;
            }
          }
          pollTimer = setTimeout(function () { self.pollPlaying(); }, LIVE_POLL_MS);
        });
      },

      /** The song ended by itself: stars, score and the record. */
      finished: function (st) {
        clearTimeout(pollTimer);
        live.finish();
        window.__plvFps = live.stats();   // read by the manual check (rAF timing)
        var waited = st.practice === 0;
        var misses = (st.mistakes || []).length;
        var hits = live.sectionNotes();
        this.score = st.score || 0;
        this.sumWaited = waited;
        this.sumHits = hits;
        this.sumMisses = misses;
        this.sumStars = stars(hits, waited ? misses : 0);
        this.sumScore = this.score;
        this.sumRecord = waited && this.score > 0 && this.score > best;
        this.phase = "summary";
        this.waitIdle();
      },

      /** ■ Parar: stop the engine and go back to the controls (no summary). */
      stop: function () {
        stopRequested = true;
        this.setting("stop_learning_song");
        running = false;
        this.stopPlaying();
      },

      stopPlaying: function () {
        clearTimeout(pollTimer);
        if (live) live.halt();
        this.phase = "setup";
        this.waitIdle();
      },

      // ------------------------------------------------------------- summary
      again: function () {
        var self = this;
        if (live) live.halt();
        this.phase = "setup";
        this.waitIdle(function () { self.start(); });
      },
      showMistakes: function () {
        var self = this;
        this.phase = "review";
        requestAnimationFrame(function () { if (live) live.review(); });
      },
      backToSummary: function () { this.phase = "summary"; },
      drag: function (type, e) {
        if (live && this.phase === "review") live.drag(type, e.clientX);
      },
      starText: function (k) { return k <= this.sumStars ? "★" : "☆"; },
      sumScoreText: function () { return formatScore(this.sumScore); },

      /** «Parando…»: keep EMPEZAR off until the engine thread has ended (5 s at most). */
      waitIdle: function (then) {
        var self = this;
        var since = Date.now();
        clearTimeout(idleTimer);
        this.stopping = true;
        (function check() {
          T.api(config.stateUrl).then(function (res) {
            if (res.ok && !res.data.busy) { self.stopping = false; if (then) then(); return; }
            if (Date.now() - since > STOP_TIMEOUT_MS) {
              self.stopping = false;
              T.toast("El piano no se ha parado. Espera un momento y vuelve a probar.");
              return;
            }
            idleTimer = setTimeout(check, POLL_MS);
          });
        })();
      },

      songData: function () { return song; },
      scoreText: function () { return formatScore(this.score); }
    };
  }

  var exported = { practicePage: practicePage, settingUrl: settingUrl, clampTempo: clampTempo,
    stepTempo: stepTempo, durationText: durationText, rangeText: rangeText,
    predictPos: predictPos, smooth: smooth, judgeHit: judgeHit, stars: stars,
    expectedKeys: expectedKeys, nextGroup: nextGroup, engineCursor: engineCursor,
    retarget: retarget, keyboardRange: keyboardRange, perNoteScore: perNoteScore };
  if (typeof window !== "undefined") {
    window.practicePage = practicePage;
    window.PLVPractice = exported;
  }
  if (typeof module !== "undefined") module.exports = exported;
})();
