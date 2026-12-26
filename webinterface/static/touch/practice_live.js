/* Live view of the touch practice screen: the grand staff scrolling with the learning
   engine, the effects canvas, the mini-keyboard, and the pure sync functions they use.
   Classic script loaded before practice.js: defines window.PLVPracticeLive, and
   module.exports for node --test. practice.js re-exports it all as PLVPractice.

   Everything per frame runs outside Alpine: closure state, direct DOM writes, and only
   the strip's transform and the canvas change per frame. */
(function () {
  "use strict";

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

  /** The biggest staff that shows every note of the song in h pixels: both staves always, and
      only the ledger lines the song uses. sp: a staff space in px; middle: the line, in spaces,
      that goes to the middle of the view; pps: px per second, as few as keep
      the notes apart, to see more of what comes. */
  function fitStaff(S, song, h) {
    var probe = S.layout(song.notes, Object.assign({}, song, { sp: 10 }));
    var lo = 3, hi = 20;      // the staves are at 5-9 and 15-19 spaces; the treble clef stands out above
    probe.items.forEach(function (it) { lo = Math.min(lo, it.y / 10 - 1.2); hi = Math.max(hi, it.y / 10 + 1.2); });
    probe.stems.forEach(function (s) {
      lo = Math.min(lo, Math.min(s.y1, s.y2) / 10 - 0.4); hi = Math.max(hi, Math.max(s.y1, s.y2) / 10 + 0.4);
    });
    var sp = Math.max(8, Math.min(30, Math.floor(h / (hi - lo) * 2) / 2));
    var gaps = [], last = null;
    song.notes.map(function (n) { return n.t; }).sort(function (a, b) { return a - b; }).forEach(function (t) {
      if (last === null || t - last > GROUP_EPS) { if (last !== null) gaps.push(t - last); last = t; }
    });
    gaps.sort(function (a, b) { return a - b; });
    var gap = gaps.length ? gaps[Math.floor(gaps.length / 10)] : 1;
    return { sp: sp, middle: (lo + hi) / 2, pps: Math.round(Math.max(90, Math.min(16 * sp, 2.4 * sp / gap))) };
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

  /** Seconds as m:ss. */
  function clock(sec) {
    var s = Math.max(0, Math.floor(sec + 1e-6));
    return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2);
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

  /** Song times of the section flags, null at the ends of the song. endIdx counts one
      message more than the last note (see song_position.end_cut). */
  function sectionTimes(notes, startIdx, endIdx) {
    var start = null, end = null, before = false, after = false;
    notes.forEach(function (n) {
      if (n.i < startIdx) before = true;
      else if (start === null || n.t < start) start = n.t;
      if (n.i >= endIdx) after = true;
      if (n.i <= endIdx - 2 && (end === null || n.t > end)) end = n.t;
    });
    return { start: before ? start : null, end: after && endIdx > 0 ? end : null };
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
      progress, line, score, combo. opts: noteNames, handColors {R, L}. */
  function createLive(refs, song, opts) {
    var S = window.PLVStaff;
    var notes = song.notes.slice().sort(function (a, b) { return a.i - b.i; });
    var L = null, strip = null, noteEls = null, items = new Map();
    var lineX = 64, built = "";
    var displayed = 0, lastShift = null, anchor = null, cap = 0, rafId = 0, lastFrame = 0;
    var practice = 0, hands = 0, future = false, startIdx = 0, endIdx = 0;
    var staleIdx = -1, beganAt = 0, synced = false;
    var cursor = null, donePtr = 0, classed = [], nextEls = [];
    var lastScore = 0, lastCombo = 0, mistakesSeen = 0, markers = [], misses = [];
    var timeEl = null, shownTime = "";
    var keyEls = new Map(), litKeys = [], lastProgress = -1, shownCombo = -1;
    var debug = !!opts.debug, frames = { n: 0, sum: 0, worst: 0, list: [] };
    var dragging = null, reviewing = false;
    var fromIdx = 0;                      // first message of this pass (a jump or the section start)
    var grabbed = false, waitSeek = 0;    // a finger moves the song / the jump not yet obeyed
    var flagEls = [], drawnFlags = "", songEnd = Math.max(0.1, song.duration || 0);
    notes.forEach(function (n) { songEnd = Math.max(songEnd, n.t); });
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
      lineX = readline ? readline.offsetLeft + readline.offsetWidth / 2 : 64;
      if (key === built) return;
      built = key;
      var fit = fitStaff(S, song, h);
      L = S.layout(song.notes, Object.assign({}, song, { sp: fit.sp, pxPerSec: fit.pps }));
      items.clear();
      L.items.forEach(function (it) { items.set(it.i, it); });
      var top = Math.round(h / 2 - fit.middle * fit.sp);
      if (!strip) {
        strip = document.createElement("div");
        refs.staffView.insertBefore(strip, refs.staffView.firstChild);
      }
      noteEls = S.buildStrip(strip, L, { names: opts.noteNames, handColors: opts.handColors }).noteEls;
      strip.style.top = top + "px";
      strip.style.setProperty("--cut", Math.max(0, -top) + "px");   // the flags stay in sight
      markers = [];
      classed = [];
      nextEls = [];
      drawnFlags = "";
      var svg = S.buildClefs(refs.clefs, L, 0);
      svg.style.marginTop = top + "px";
      refs.clefs.style.width = svg.getAttribute("width") + "px";
      showTimeBetweenClefs(top + 12.4 * fit.sp);
      var lo = Infinity, hi = -Infinity;
      notes.forEach(function (n) { lo = Math.min(lo, n.n); hi = Math.max(hi, n.n); });
      if (lo === Infinity) { lo = 48; hi = 72; }
      keyEls = buildKeys(refs.keys, keyboardRange(refs.keys.clientWidth, lo, hi));
      litKeys = [];
      lastShift = null;
    }

    /** Where the song is and how long it lasts, in the clef panel between both staves: no note
        passes there. */
    function showTimeBetweenClefs(y) {
      timeEl = document.createElement("div");
      timeEl.className = "staff-time";
      timeEl.style.top = Math.round(y) + "px";
      ["b", "small"].forEach(function (tag) { timeEl.appendChild(document.createElement(tag)); });
      timeEl.lastChild.textContent = clock(Math.round(songEnd));
      refs.clefs.appendChild(timeEl);
      shownTime = "";
      showTime();
    }

    function showTime() {
      var text = clock(Math.min(displayed, songEnd));
      if (text === shownTime || !timeEl) return;
      shownTime = text;
      timeEl.firstChild.textContent = text;
    }

    /** The place got another size (it was not laid out yet, or the screen was turned): draw the
        score again for it and put back what was marked. */
    function refit() {
      if (!built || !refs.staffView.clientHeight) return;
      var was = built, missed = misses.slice(), cur = cursor;
      prepare(opts.noteNames);
      if (built === was) return;
      clearMarks();
      cursor = null;
      if (cur) setCursor(cur);
      else if (anchor && rafId) lightKeys(nextGroup(notes, anchor.idx, hands));
      missed.forEach(addMarker);
      drawSection();
      place(displayed);
    }
    if (window.ResizeObserver) {
      var watch = new window.ResizeObserver(refit);
      watch.observe(refs.staffView);
      watch.observe(refs.keys);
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
        if (debug) {
          frames.n++; frames.sum += dt; frames.worst = Math.max(frames.worst, dt);
          if (frames.list.length < 3600) frames.list.push(dt);
        }
        var target = anchor.running
          ? Math.min(cap, anchor.pos + Math.max(0, now - anchor.receivedAtMs) / 1000 * anchor.tempo / 100)
          : anchor.pos;
        if (!grabbed) displayed = smooth(displayed, target, dt);
        place(displayed);
        showProgress();
      }
      lastFrame = now;
      fx.draw(now);
    }

    // ---- classes, keys and markers: only when the engine position changes
    function clearMarks() {
      classed.forEach(function (e) { e.classList.remove("ok", "past"); });
      classed = [];
      donePtr = 0;
      while (donePtr < notes.length && notes[donePtr].i < fromIdx) donePtr++;   // not in the section
      markers.forEach(function (m) { if (m.parentNode) m.parentNode.removeChild(m); });
      markers = [];
      misses = [];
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
      misses.push(t);
    }

    function setCursor(cur) {
      if (cursor && cur.done < cursor.done - 1) clearMarks();   // the loop started again
      markDone(cur.done);
      if (!cursor || cur.idx !== cursor.idx) lightKeys(nextGroup(notes, cur.idx, hands));
      cursor = cur;
    }

    /** Mode 0: the waited group was played; mark it and move the halo and the keys on
        now, without waiting for the engine to light the next group. */
    function groupPlayed(group) {
      var last = -1;
      group.forEach(function (n) { last = Math.max(last, n.i); });
      if (last >= 0) markDone(last);
      if (!group.length) return;
      var t0 = group[0].t, after = Infinity;
      notes.forEach(function (n) {
        if (n.t > t0 + GROUP_EPS && forHand(n, hands) && n.i < after) after = n.i;
      });
      lightKeys(nextGroup(notes, after, hands));
    }

    function hitEffects(st, now) {
      var delta = st.score - lastScore;
      if (practice === 0 && cursor && (delta > 0 || st.combo > lastCombo)) {
        groupPlayed(nextGroup(notes, cursor.idx, hands));
      }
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

    /** New mistakes come from the count (mistakes_total; positions are not sent). The engine
        times them on its own clock; on the strip they go on the note waited for. */
    function mistakeMarks(st, now) {
      var total = mistakesTotal(st);
      if (total < mistakesSeen) mistakesSeen = total;   // the loop started again
      if (total > mistakesSeen && cursor) {
        var t = isFinite(cursor.hi) ? cursor.hi : displayed;
        for (var k = mistakesSeen; k < total; k++) addMarker(t);
        fx.flash(fxX(), "#ff4d5e", now);
      }
      mistakesSeen = total;
    }

    /** Flags on the strip and the section on the song bar. */
    function drawSection() {
      var s = sectionTimes(notes, startIdx, endIdx);
      var key = s.start + "/" + s.end;
      if (key === drawnFlags || !L) return;
      drawnFlags = key;
      flagEls.forEach(function (m) { if (m.parentNode) m.parentNode.removeChild(m); });
      flagEls = [];
      ["start", "end"].forEach(function (side) {
        if (s[side] === null) return;
        var m = document.createElement("div");
        m.className = "sec-flag sec-" + side;
        m.style.left = (xOf(s[side]) + (side === "start" ? -14 : 14)) + "px";
        strip.appendChild(m);
        flagEls.push(m);
      });
      var a = (s.start || 0) / songEnd, b = s.end === null ? 1 : s.end / songEnd;
      refs.band.style.left = (a * 100).toFixed(2) + "%";
      refs.band.style.width = (Math.max(0.005, b - a) * 100).toFixed(2) + "%";
      refs.band.classList.toggle("on", s.start !== null || s.end !== null);
    }

    function setSection(from, to) { startIdx = from || 0; endIdx = to || 0; drawSection(); }

    function showProgress() {
      showTime();
      var p = Math.max(0, Math.min(1, displayed / songEnd));
      if (Math.abs(p - lastProgress) < 0.001) return;
      lastProgress = p;
      refs.progress.style.transform = refs.line.style.transform = "scaleX(" + p.toFixed(3) + ")";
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
        setSection(before.start_idx, before.end_idx);
        fromIdx = startIdx;
        grabbed = false;
        waitSeek = 0;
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
        refs.progress.style.transform = refs.line.style.transform = "scaleX(0)";
        fx.clear();
        frames = { n: 0, sum: 0, worst: 0, list: [] };   // only filled with ?debug=1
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
        if (grabbed || waitSeek > (st.seek_done || 0)) return;   // from before the jump
        if (st.start_idx !== undefined) setSection(st.start_idx, st.end_idx);
        fromIdx = st.from_idx === undefined ? startIdx : st.from_idx;
        if (waitSeek) {
          waitSeek = 0;
          synced = true;
          cursor = null;
          clearMarks();
          lastScore = st.score; lastCombo = st.combo; mistakesSeen = mistakesTotal(st);
          refs.score.textContent = formatScore(st.score);
          anchor = { pos: displayed, receivedAtMs: now, tempo: st.tempo || 100, practice: practice,
            running: false, idx: -1, hi: Infinity };
        }
        if (!synced) {
          if (st.idx === staleIdx && now - beganAt < STALE_MS) return;
          synced = true;
        }
        if (typeof st.hands === "number") hands = st.hands;
        hitEffects(st, now);
        var cur = engineCursor(notes, st.idx, practice, hands, fromIdx);
        mistakeMarks(st, now);
        setAnchor(retarget(anchor, cur, st.tempo || 100, now, notes));
        setCursor(cur);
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

      // ---- moving the song while it plays: grab, moveTo / moveBy, drop, then seekSent
      grab: function () { grabbed = true; fx.clear(); lightKeys([]); },
      moveTo: function (t) { displayed = Math.max(0, Math.min(songEnd, t)); place(displayed); },
      moveBy: function (px) { this.moveTo(displayed - px / L.pxPerSec); },
      /** The finger is up: wait where it is. Returns the position (s). */
      drop: function () { grabbed = false; waitSeek = Infinity; anchor.running = false; anchor.pos = displayed; return displayed; },
      /** The request's number, or 0 when it failed: follow the engine again. */
      seekSent: function (n) { waitSeek = n || 0; },
      position: function () { return Math.max(0, displayed); },
      songSeconds: function () { return songEnd; },
      setSection: setSection,

      halt: function () {
        grabbed = false;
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

      /** rAF timing of the last run (?debug=1 only). */
      stats: function () {
        var sorted = frames.list.slice().sort(function (a, b) { return b - a; });
        return { frames: frames.n, meanFps: frames.n ? 1000 / (frames.sum / frames.n) : 0,
          p5Fps: sorted.length ? 1000 / sorted[Math.floor(sorted.length * 0.05)] : 0,
          worstMs: frames.worst };
      },

      /** Notes the player had to play in the section (mode 0 hits when it ends). */
      sectionNotes: function () {
        var end = endIdx > fromIdx ? endIdx : Infinity;
        return notes.filter(function (n) { return n.i >= fromIdx && n.i < end && forHand(n, hands); }).length;
      },
    };
  }

  /** Mistakes of the run: mistakes_total (an old server sent a mistakes list instead). */
  function mistakesTotal(st) {
    return typeof st.mistakes_total === "number" ? st.mistakes_total : (st.mistakes || []).length;
  }

  function formatScore(v) { return String(v).replace(/\B(?=(\d{3})+(?!\d))/g, "."); }

  var exported = {
    predictPos: predictPos,
    smooth: smooth,
    judgeHit: judgeHit,
    stars: stars,
    expectedKeys: expectedKeys,
    nextGroup: nextGroup,
    engineCursor: engineCursor,
    retarget: retarget,
    keyboardRange: keyboardRange,
    sectionTimes: sectionTimes,
    perNoteScore: perNoteScore,
    createLive: createLive,
    forHand: forHand,
    fitStaff: fitStaff,
    clock: clock,
    mistakesTotal: mistakesTotal,
    formatScore: formatScore,
  };
  if (typeof window !== "undefined") window.PLVPracticeLive = exported;
  if (typeof module !== "undefined") module.exports = exported;
})();
