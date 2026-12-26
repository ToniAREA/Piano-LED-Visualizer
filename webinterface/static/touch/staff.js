/* Grand-staff renderer for the touch practice screen.
   Time-proportional spacing (x = leadIn + t * pxPerSec), so the strip can scroll at
   constant speed under a fixed reading line. The SVG is built once, in chunks of at
   most 4096 px (the GPU texture limit on the Pi), and only moved with translateX.
   No beams and no external fonts: clefs, accidentals and flags are SVG paths.
   Element budget: per note only the head and its name are separate elements (they are
   recolored on hit/miss); stems, flags, dots, ledgers and accidentals are merged into
   a few <path> elements per chunk.
   Classic script: defines window.PLVStaff, and module.exports for node --test. */
var PLVStaff = (function () {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var CHUNK = 4096;

  // --- pitch spelling ------------------------------------------------------
  var SHARP_SPELL = [[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [3, 0], [3, 1], [4, 0], [4, 1], [5, 0], [5, 1], [6, 0]];
  var FLAT_SPELL = [[0, 0], [1, -1], [1, 0], [2, -1], [2, 0], [3, 0], [4, -1], [4, 0], [5, -1], [5, 0], [6, -1], [6, 0]];
  var LETTER_NAMES = ["Do", "Re", "Mi", "Fa", "Sol", "La", "Si"];
  // Order in which sharps / flats enter a key signature, as letter indices (C = 0).
  var SHARP_ORDER = [3, 0, 4, 1, 5, 2, 6];  // Fa Do Sol Re La Mi Si
  var FLAT_ORDER = [6, 2, 5, 1, 4, 0, 3];   // Si Mi La Re Sol Do Fa
  var SHARP_KEYS = { C: 0, G: 1, D: 2, A: 3, E: 4, B: 5, "F#": 6, "C#": 7,
    Am: 0, Em: 1, Bm: 2, "F#m": 3, "C#m": 4, "G#m": 5, "D#m": 6, "A#m": 7 };
  var FLAT_KEYS = { F: 1, Bb: 2, Eb: 3, Ab: 4, Db: 5, Gb: 6, Cb: 7,
    Dm: 1, Gm: 2, Cm: 3, Fm: 4, Bbm: 5, Ebm: 6, Abm: 7 };
  // Staff steps of each key-signature sign (treble; the bass clef is 2 steps lower).
  var SHARP_STEPS = [8, 5, 9, 6, 3, 7, 4];
  var FLAT_STEPS = [4, 7, 3, 6, 2, 5, 1];
  var CLEF_BASE = { treble: 30, bass: 18 };  // diatonic number of the bottom line: E4, G2

  function isFlatKey(keySig) {
    return Object.prototype.hasOwnProperty.call(FLAT_KEYS, keySig);
  }

  /** {letterIndex: alter} imposed by the key signature. */
  function keyAlters(keySig) {
    var alters = {};
    if (isFlatKey(keySig)) {
      FLAT_ORDER.slice(0, FLAT_KEYS[keySig]).forEach(function (l) { alters[l] = -1; });
    } else if (Object.prototype.hasOwnProperty.call(SHARP_KEYS, keySig)) {
      SHARP_ORDER.slice(0, SHARP_KEYS[keySig]).forEach(function (l) { alters[l] = 1; });
    }
    return alters;
  }

  /** {letter, alter, dia}: dia is the diatonic number (C4 = 28). */
  function spell(midi, keySig) {
    var pc = ((midi % 12) + 12) % 12;
    var s = (isFlatKey(keySig) ? FLAT_SPELL : SHARP_SPELL)[pc];
    var octave = Math.floor(midi / 12) - 1;
    return { letter: s[0], alter: s[1], dia: octave * 7 + s[0] };
  }

  function accidentalSign(alter, keyAlter) {
    if (alter === keyAlter) return "";
    return alter === 1 ? "#" : alter === -1 ? "b" : "n";
  }

  /** Staff step from the bottom line and the accidental the key signature leaves to draw.
      "n" (natural) is returned when a note cancels a sign of the key signature. */
  function staffPos(midi, clef, keySig) {
    var s = spell(midi, keySig);
    return {
      step: s.dia - CLEF_BASE[clef === "bass" ? "bass" : "treble"],
      accidental: accidentalSign(s.alter, keyAlters(keySig)[s.letter] || 0),
    };
  }

  function clefFor(note) {
    if (note.h === "R") return "treble";
    if (note.h === "L") return "bass";
    return note.n >= 60 ? "treble" : "bass";
  }

  /** Spanish name; black keys take a flat only when accidental is "b". */
  function noteName(midi, accidental) {
    var pc = ((midi % 12) + 12) % 12;
    var s = (accidental === "b" ? FLAT_SPELL : SHARP_SPELL)[pc];
    return LETTER_NAMES[s[0]] + (s[1] === 1 ? "#" : s[1] === -1 ? "b" : "");
  }

  // --- durations -----------------------------------------------------------
  var FIGURES = [
    ["w", 1, 6], ["w", 0, 4], ["h", 1, 3], ["h", 0, 2], ["q", 1, 1.5], ["q", 0, 1],
    ["8", 1, 0.75], ["8", 0, 0.5], ["16", 1, 0.375], ["16", 0, 0.25],
  ];

  /** Nearest figure (log scale) to dSec measured in quarter-note beats of beatSec. */
  function quantize(dSec, beatSec) {
    var ratio = beatSec > 0 ? dSec / beatSec : 1;
    if (!(ratio >= 0.25)) return { value: "16", dots: 0 };
    var best = FIGURES[0], bestDist = Infinity;
    for (var k = 0; k < FIGURES.length; k++) {
      var dist = Math.abs(Math.log(ratio / FIGURES[k][2]));
      if (dist < bestDist - 1e-9) { best = FIGURES[k]; bestDist = dist; }
    }
    return { value: best[0], dots: best[1] };
  }

  // --- layout --------------------------------------------------------------
  // Vertical geometry in staff spaces (sp): treble lines at 5..9 sp, bass at 15..19 sp,
  // room for four ledger lines above and below; total height 24 sp.
  var TREBLE_BOTTOM = 9, BASS_BOTTOM = 19, HEIGHT_SP = 24;

  function yOf(clef, step, sp) {
    return (clef === "bass" ? BASS_BOTTOM : TREBLE_BOTTOM) * sp - step * sp / 2;
  }

  function headSize(sp) {
    return { rx: 0.86 * sp, ry: 0.56 * sp };
  }

  /** Time-proportional layout of the notes. opts: pxPerSec (160), leadIn (400), sp (12),
      and the song_notes fields tempo_us, time_signature, key_sig, duration. */
  function layout(notes, opts) {
    opts = opts || {};
    var pps = opts.pxPerSec || 160;
    var leadIn = opts.leadIn != null ? opts.leadIn : 400;
    var sp = opts.sp || 12;
    var keySig = opts.key_sig || null;
    var beatSec = (opts.tempo_us || 500000) / 1e6;
    var ts = opts.time_signature || [4, 4];
    var hd = headSize(sp);
    var alters = keyAlters(keySig);

    var sorted = (notes || []).slice().sort(function (a, b) { return a.t - b.t || a.n - b.n; });
    var endT = opts.duration || 0;
    sorted.forEach(function (n) { endT = Math.max(endT, n.t + n.d); });

    // Bars: song_notes gives every measure start (all time signatures and tempos);
    // otherwise they come from the first signature, where a one-beat-or-less
    // "measure" (e.g. 1/8, a pickup marker) is not drawn.
    var barTimes = [];
    var barSec = ts[0] >= 2 ? ts[0] * (4 / ts[1]) * beatSec : 0;
    if (Array.isArray(opts.bars) && opts.bars.length) {
      barTimes = opts.bars.slice().sort(function (a, b) { return a - b; });
    } else if (barSec > 0) {
      for (var bt = 0; bt < endT - 1e-6; bt += barSec) barTimes.push(bt);
    }
    var bars = [];
    barTimes.forEach(function (bt2) {
      if (bt2 > 1e-6 && bt2 < endT - 1e-6) bars.push(leadIn + bt2 * pps);
    });
    // Measure index of a time (for accidentals): -1 when there are no bars.
    function measureOf(t) {
      if (!barTimes.length) return -1;
      var lo = 0, hi = barTimes.length - 1;
      if (t + 1e-3 < barTimes[0]) return 0;
      while (lo < hi) {
        var mid = (lo + hi + 1) >> 1;
        if (barTimes[mid] <= t + 1e-3) lo = mid; else hi = mid - 1;
      }
      return lo + 1;
    }

    // Items, with accidentals that hold for the rest of the bar on the same staff step.
    // Local beat (seconds per quarter note) of each bar, so a tempo change mid-song keeps
    // the figures: the bar's length over its beats. The first time signature gives the
    // beats, unless it is a pickup marker (< 2 beats), then the usual bar at the first
    // tempo does. The first and last bars may be partial: they take their neighbour's.
    // Without bars, the first tempo.
    var barLen = [];
    for (var b = 0; b + 1 < barTimes.length; b++) barLen.push(barTimes[b + 1] - barTimes[b]);
    if (barLen.length >= 2 && barLen[0] < barLen[1] * 0.9) barLen[0] = barLen[1];
    if (barLen.length) barLen.push(barLen[barLen.length - 1]);
    var quartersPerBar = ts[0] * 4 / ts[1];
    if (ts[0] < 2 && barLen.length) {
      var sortedLen = barLen.slice().sort(function (a, b2) { return a - b2; });
      quartersPerBar = Math.max(0.5, Math.round(2 * sortedLen[sortedLen.length >> 1] / beatSec) / 2);
    }
    function beatAt(t) {
      var m = measureOf(t);
      if (m < 0 || !barLen.length) return beatSec;
      var len = barLen[Math.max(0, Math.min(barLen.length - 1, m - 1))];
      return len > 0 ? len / quartersPerBar : beatSec;
    }

    var items = [], state = {}, stateBar = null;
    sorted.forEach(function (n) {
      var clef = clefFor(n);
      var s = spell(n.n, keySig);
      var step = s.dia - CLEF_BASE[clef];
      var bar = measureOf(n.t);
      if (bar !== stateBar || bar < 0) { state = {}; stateBar = bar; }
      var key = clef + step;
      var current = Object.prototype.hasOwnProperty.call(state, key) ? state[key] : (alters[s.letter] || 0);
      var accidental = accidentalSign(s.alter, current);
      state[key] = s.alter;
      var q = quantize(n.d, beatAt(n.t));
      var y = yOf(clef, step, sp);
      var ledger = [];
      for (var ls = -2; ls >= step; ls -= 2) ledger.push(yOf(clef, ls, sp));
      for (var hs = 10; hs <= step; hs += 2) ledger.push(yOf(clef, hs, sp));
      items.push({
        x: leadIn + n.t * pps, y: y, clef: clef, value: q.value, dots: q.dots,
        accidental: accidental, ledger: ledger, stemUp: step < 4,
        name: noteName(n.n, s.alter === -1 ? "b" : "#"), i: n.i, h: n.h || null,
        step: step, t: n.t, dx: 0, accDx: 0,
      });
    });

    // Chords: same staff, same onset (within 20 ms) and same figure share one stem.
    var groups = [], byOnset = {};
    items.forEach(function (it) {
      var onset = it.clef + ":" + Math.round(it.t / 0.02);
      var gkey = onset + ":" + it.value + it.dots;
      var g = byOnset[gkey];
      if (!g) {
        g = byOnset[gkey] = { onset: onset, value: it.value, dots: it.dots, items: [] };
        groups.push(g);
      }
      g.items.push(it);
    });
    var voices = {};
    groups.forEach(function (g) { (voices[g.onset] = voices[g.onset] || []).push(g); });

    var shift = 2 * hd.rx - 1;
    function avgStep(gr) {
      return gr.items.reduce(function (a, it) { return a + it.step; }, 0) / gr.items.length;
    }
    groups.forEach(function (g) {
      g.items.sort(function (a, b) { return a.step - b.step; });
      var lo = g.items[0].step, hi = g.items[g.items.length - 1].step;
      var siblings = voices[g.onset];
      if (siblings.length > 1) {
        // Two figures at once on one staff: upper voice stems up, the others down.
        g.up = siblings.every(function (o) { return o === g || avgStep(o) <= avgStep(g); });
      } else {
        g.up = (hi - 4) < (4 - lo);  // a note on the middle line stems down
      }
      g.shift = 0;
    });
    // Upper-voice heads a second (or less) away from a lower-voice head move right.
    groups.forEach(function (g) {
      if (!g.up) return;
      var clash = voices[g.onset].some(function (o) {
        return !o.up && o.items.some(function (a) {
          return g.items.some(function (b) { return Math.abs(a.step - b.step) <= 1; });
        });
      });
      if (clash) g.shift = shift;
    });

    var stems = [];
    groups.forEach(function (g) {
      var up = g.up;
      g.items.forEach(function (it) { it.stemUp = up; });

      // Seconds: alternate heads move to the other side of the stem.
      var order = up ? g.items : g.items.slice().reverse();
      for (var k = 1; k < order.length; k++) {
        if (Math.abs(order[k].step - order[k - 1].step) === 1 && order[k - 1].dx === 0) {
          order[k].dx = up ? shift : -shift;
        }
      }
      g.items.forEach(function (it) { it.dx += g.shift; });

      // Accidentals from the top down, in columns that keep a sixth apart.
      var minDx = Math.min.apply(null, g.items.map(function (it) { return it.dx; }));
      var cols = [];
      g.items.slice().reverse().forEach(function (it) {
        if (!it.accidental) return;
        var c = 0;
        while (cols[c] && cols[c].some(function (st) { return Math.abs(st - it.step) < 6; })) c++;
        (cols[c] = cols[c] || []).push(it.step);
        it.accDx = minDx - hd.rx - 0.95 * sp - c * 0.95 * sp;
      });

      if (g.value === "w") return;
      var x = g.items[0].x + g.shift;
      var yLo = g.items[0].y, yHi = g.items[g.items.length - 1].y;  // yLo is lower on the page
      var mid = yOf(g.items[0].clef, 4, sp);
      var stem;
      if (up) {
        var tip = Math.min(yHi - 3.5 * sp, mid);
        stem = { x: x + hd.rx - 0.6, y1: yLo, y2: tip };
      } else {
        var tipDown = Math.max(yLo + 3.5 * sp, mid);
        stem = { x: x - hd.rx + 0.6, y1: yHi, y2: tipDown };
      }
      stem.up = up;
      stem.value = g.value;
      stem.is = g.items.map(function (it) { return it.i; });
      stems.push(stem);
    });

    items.sort(function (a, b) { return a.x - b.x || a.step - b.step; });
    return {
      width: Math.ceil(leadIn + endT * pps + leadIn), height: HEIGHT_SP * sp,
      items: items, bars: bars, stems: stems, sp: sp, keySig: keySig,
      leadIn: leadIn, pxPerSec: pps,
    };
  }

  // --- glyphs (staff-space units, y down) ---------------------------------
  // Only absolute M/L/C/Z commands, so they can be scaled and moved by pathAt().
  var GLYPH = {
    // Treble clef, origin on the G line; stroked.
    treble: "M 1.5 -0.05 C 1.5 0.5 0.8 0.5 0.75 0 C 0.7 -0.6 1.6 -0.75 2.05 -0.25 " +
      "C 2.5 0.3 2.0 1.05 1.3 1.05 C 0.4 1.05 -0.05 0.4 0.15 -0.45 C 0.35 -1.2 1.2 -1.8 1.55 -2.6 " +
      "C 1.8 -3.2 1.85 -4.3 1.5 -4.4 C 1.1 -4.4 0.95 -3.5 1.05 -3.0 C 1.2 -1.0 1.5 1.0 1.55 2.2 " +
      "C 1.6 2.9 0.6 3.0 0.55 2.4",
    trebleDot: [0.85, 2.35, 0.32],
    // Bass clef, origin on the F line; stroked, plus three filled dots.
    bass: "M 0.3 -0.1 C 0.3 -0.9 1.0 -1.05 1.35 -1.0 C 2.1 -0.9 2.25 -0.2 2.15 0.35 " +
      "C 1.95 1.4 1.0 2.1 0.1 2.6",
    bassDots: [[0.42, 0, 0.4], [2.65, -0.5, 0.17], [2.65, 0.5, 0.17]],
    sharpThin: "M -0.3 -1.2 L -0.3 1.45 M 0.3 -1.45 L 0.3 1.2",
    sharpThick: "M -0.6 -0.25 L 0.6 -0.6 M -0.6 0.6 L 0.6 0.25",
    flatThin: "M -0.4 -1.9 L -0.4 0.55 C 0.4 0.1 0.65 -0.55 -0.4 -0.3",
    naturalThin: "M -0.35 -1.3 L -0.35 0.55 M 0.35 1.3 L 0.35 -0.55",
    naturalThick: "M -0.35 0.55 L 0.35 0.35 M -0.35 -0.35 L 0.35 -0.55",
    flag: "M 0 0 C 0.1 0.9 1.3 1.2 1.05 2.7 C 1.0 1.8 0.45 1.3 0 0.75 Z",
  };

  function r1(v) { return Math.round(v * 10) / 10; }

  /** Glyph path d scaled by sp, flipped vertically when flipY, moved to (ox, oy). */
  function pathAt(d, ox, oy, sp, flipY) {
    var parts = d.split(" "), out = [], coord = 0;
    for (var k = 0; k < parts.length; k++) {
      var p = parts[k];
      if (/^[A-Za-z]$/.test(p)) { out.push(p); coord = 0; continue; }
      var v = parseFloat(p) * sp;
      if (coord % 2 === 0) out.push(r1(ox + v));
      else out.push(r1(oy + (flipY ? -v : v)));
      coord++;
    }
    return out.join(" ");
  }

  function circleAt(cx, cy, r) {
    return "M " + r1(cx - r) + " " + r1(cy) + " a " + r1(r) + " " + r1(r) + " 0 1 0 " + r1(2 * r) +
      " 0 a " + r1(r) + " " + r1(r) + " 0 1 0 " + r1(-2 * r) + " 0 ";
  }

  /** Path data of one accidental sign ("#", "b" or "n"; anything else draws nothing). */
  function accidentalD(sign, x, y, sp) {
    if (sign === "#") return { thin: pathAt(GLYPH.sharpThin, x, y, sp) + " ", thick: pathAt(GLYPH.sharpThick, x, y, sp) + " " };
    if (sign === "b") return { thin: pathAt(GLYPH.flatThin, x, y, sp) + " ", thick: "" };
    if (sign === "n") return { thin: pathAt(GLYPH.naturalThin, x, y, sp) + " ", thick: pathAt(GLYPH.naturalThick, x, y, sp) + " " };
    return { thin: "", thick: "" };
  }

  /** Both clefs and the key signature, from x = 0: {clef, dots, accThin, accThick, width}. */
  function clefAndKey(sp, keySig) {
    // Close together: what they take is lost for the notes to come.
    var LEFT = 0.25 * sp, KEY = 3.85 * sp, STEP = 0.8 * sp;
    var clef = pathAt(GLYPH.treble, LEFT, yOf("treble", 2, sp), sp) + " " +
      pathAt(GLYPH.bass, LEFT, yOf("bass", 6, sp), sp);
    var dots = circleAt(LEFT + GLYPH.trebleDot[0] * sp, yOf("treble", 2, sp) + GLYPH.trebleDot[1] * sp,
      GLYPH.trebleDot[2] * sp);
    GLYPH.bassDots.forEach(function (d) {
      dots += circleAt(LEFT + d[0] * sp, yOf("bass", 6, sp) + d[1] * sp, d[2] * sp);
    });
    var out = { clef: clef, dots: dots, accThin: "", accThick: "" };
    var nSharps = SHARP_KEYS[keySig] || 0, nFlats = FLAT_KEYS[keySig] || 0;
    ["treble", "bass"].forEach(function (c) {
      var off = c === "bass" ? -2 : 0;
      for (var k = 0; k < nSharps; k++) {
        var a = accidentalD("#", KEY + k * STEP, yOf(c, SHARP_STEPS[k] + off, sp), sp);
        out.accThin += a.thin; out.accThick += a.thick;
      }
      for (var k2 = 0; k2 < nFlats; k2++) {
        var a2 = accidentalD("b", KEY + k2 * STEP, yOf(c, FLAT_STEPS[k2] + off, sp), sp);
        out.accThin += a2.thin; out.accThick += a2.thick;
      }
    });
    out.width = Math.ceil(nSharps || nFlats ? KEY + Math.max(nSharps, nFlats) * STEP : 3.3 * sp);
    return out;
  }

  /** The fixed panel beside the scrolling strip: staff lines, both clefs and the key
      signature of layout L, in an SVG of the given width (emptied container first). */
  function buildClefs(container, L, width) {
    var sp = L.sp;
    while (container.firstChild) container.removeChild(container.firstChild);
    var head = clefAndKey(sp, L.keySig);
    var w = Math.max(width || 0, head.width);
    var lines = "";
    ["treble", "bass"].forEach(function (clef) {
      for (var s = 0; s <= 8; s += 2) {
        var y = r1(yOf(clef, s, sp)) + 0.5;
        lines += "M 0 " + y + " L " + w + " " + y + " ";
      }
    });
    var trebleTop = yOf("treble", 8, sp), bassBottom = yOf("bass", 0, sp);
    var svg = el("svg", { width: w, height: L.height, viewBox: "0 0 " + w + " " + L.height,
      "class": "staff-clefs-svg" });
    el("path", { d: lines, "class": "st-lines" }, svg);
    el("path", { d: "M 1 " + trebleTop + " L 1 " + bassBottom, "class": "st-bars" }, svg);
    el("path", { d: head.clef, "class": "st-clef" }, svg);
    el("path", { d: head.dots, "class": "st-fill" }, svg);
    if (head.accThin) el("path", { d: head.accThin, "class": "st-acc" }, svg);
    if (head.accThick) el("path", { d: head.accThick, "class": "st-acc-thick" }, svg);
    container.appendChild(svg);
    return svg;
  }

  // --- DOM -----------------------------------------------------------------
  function el(tag, attrs, parent) {
    var e = document.createElementNS(SVG_NS, tag);
    for (var k in attrs) if (Object.prototype.hasOwnProperty.call(attrs, k)) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }

  function inkFor(rgb) {
    var lum = (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255;
    return lum > 0.55 ? "#111" : "#fff";
  }

  /** Builds the strip into container (emptied first). opts: names (bool), handColors
      {R: [r,g,b], L: [r,g,b]}. Returns {noteEls: Map<i, [head, name?]>}. */
  function buildStrip(container, L, opts) {
    opts = opts || {};
    var sp = L.sp, hd = headSize(sp);
    while (container.firstChild) container.removeChild(container.firstChild);
    container.classList.add("staff-strip");
    container.style.width = L.width + "px";
    container.style.height = L.height + "px";
    var colors = opts.handColors || {};
    ["R", "L"].forEach(function (h) {
      var c = colors[h];
      if (Array.isArray(c) && c.length === 3) {
        container.style.setProperty("--hand-" + h, "rgb(" + c.join(",") + ")");
        container.style.setProperty("--ink-" + h, inkFor(c));
      }
    });

    var nChunks = Math.max(1, Math.ceil(L.width / CHUNK));
    var chunks = [];
    for (var k = 0; k < nChunks; k++) {
      var w = Math.min(CHUNK, L.width - k * CHUNK);
      chunks.push({
        x0: k * CHUNK, w: w, lines: "", bars: "", ledger: "", stems: "", flags: "", dots: "",
        accThin: "", accThick: "", heads: document.createDocumentFragment(),
        names: document.createDocumentFragment(),
      });
    }
    function chunkOf(x) { return chunks[Math.max(0, Math.min(nChunks - 1, Math.floor(x / CHUNK)))]; }

    var trebleTop = yOf("treble", 8, sp), bassBottom = yOf("bass", 0, sp);
    chunks.forEach(function (c) {
      ["treble", "bass"].forEach(function (clef) {
        for (var s = 0; s <= 8; s += 2) {
          var y = r1(yOf(clef, s, sp)) + 0.5;
          c.lines += "M 0 " + y + " L " + c.w + " " + y + " ";
        }
      });
    });

    function barAt(x, c) {
      var lx = r1(x - c.x0);
      c.bars += "M " + lx + " " + trebleTop + " L " + lx + " " + bassBottom + " ";
    }
    barAt(1, chunks[0]);
    L.bars.forEach(function (x) { barAt(x, chunkOf(x)); });
    var last = chunks[nChunks - 1];
    barAt(L.width - 6, last);
    barAt(L.width - 2, last);

    // Clefs and key signature at the start of the strip.
    var first = chunks[0];
    var head = clefAndKey(sp, L.keySig);
    first.accThin += head.accThin;
    first.accThick += head.accThick;

    function accidentalPath(c, sign, x, y) {
      var a = accidentalD(sign, x, y, sp);
      c.accThin += a.thin;
      c.accThick += a.thick;
    }

    var noteEls = new Map();
    L.items.forEach(function (it) {
      var c = chunkOf(it.x);
      var hx = it.x - c.x0 + it.dx;
      var open = it.value === "w" || it.value === "h";
      var hcls = "h-" + (it.h === "R" || it.h === "L" ? it.h : "N");
      var head = el("ellipse", {
        cx: r1(hx), cy: r1(it.y), rx: r1(hd.rx), ry: r1(hd.ry),
        "class": "nh " + hcls + (open ? " open" : ""), "data-i": it.i,
      });
      c.heads.appendChild(head);
      var list = [head];
      if (opts.names) {
        var txt = el("text", { x: r1(hx), y: r1(it.y), "class": "nn " + hcls + (open ? " open" : "") });
        txt.textContent = it.name;
        c.names.appendChild(txt);
        list.push(txt);
      }
      noteEls.set(it.i, list);

      it.ledger.forEach(function (ly) {
        var lyr = r1(ly) + 0.5;
        c.ledger += "M " + r1(hx - hd.rx - 0.45 * sp) + " " + lyr + " L " + r1(hx + hd.rx + 0.45 * sp) + " " + lyr + " ";
      });
      if (it.accidental) accidentalPath(c, it.accidental, it.x - c.x0 + it.accDx, it.y);
      if (it.dots) {
        var dy = it.step % 2 === 0 ? -sp / 2 : 0;  // a head on a line puts its dot in the space above
        var dotX = it.x - c.x0 + Math.max(0, it.dx) + hd.rx + 0.55 * sp;
        c.dots += circleAt(dotX, it.y + dy, 0.18 * sp);
      }
    });

    L.stems.forEach(function (s) {
      var c = chunkOf(s.x);
      var sx = r1(s.x - c.x0);
      c.stems += "M " + sx + " " + r1(s.y1) + " L " + sx + " " + r1(s.y2) + " ";
      var nFlags = s.value === "8" ? 1 : s.value === "16" ? 2 : 0;
      for (var f = 0; f < nFlags; f++) {
        var fy = s.y2 + (s.up ? 1 : -1) * f * 0.8 * sp;
        c.flags += pathAt(GLYPH.flag, s.x - c.x0 - 0.6, fy, sp, !s.up) + " ";
      }
    });

    var frag = document.createDocumentFragment();
    chunks.forEach(function (c, k) {
      var svg = el("svg", {
        width: c.w, height: L.height, viewBox: "0 0 " + c.w + " " + L.height, "class": "staff-chunk",
      });
      svg.style.left = c.x0 + "px";
      el("path", { d: c.lines, "class": "st-lines" }, svg);
      if (c.bars) el("path", { d: c.bars, "class": "st-bars" }, svg);
      if (c.ledger) el("path", { d: c.ledger, "class": "st-ledger" }, svg);
      if (k === 0) {
        el("path", { d: head.clef, "class": "st-clef" }, svg);
        el("path", { d: head.dots, "class": "st-fill" }, svg);
      }
      if (c.stems) el("path", { d: c.stems, "class": "st-stems" }, svg);
      if (c.flags) el("path", { d: c.flags, "class": "st-fill" }, svg);
      if (c.dots) el("path", { d: c.dots, "class": "st-fill" }, svg);
      if (c.accThin) el("path", { d: c.accThin, "class": "st-acc" }, svg);
      if (c.accThick) el("path", { d: c.accThick, "class": "st-acc-thick" }, svg);
      svg.appendChild(c.heads);
      if (opts.names) {
        var g = el("g", { "class": "st-names", "font-size": r1(0.64 * sp) }, svg);
        g.appendChild(c.names);
      }
      frag.appendChild(svg);
    });
    container.appendChild(frag);
    return { noteEls: noteEls };
  }

  return {
    quantize: quantize, staffPos: staffPos, clefFor: clefFor, noteName: noteName,
    layout: layout, buildStrip: buildStrip, buildClefs: buildClefs, CHUNK: CHUNK,
  };
})();
if (typeof window !== "undefined") window.PLVStaff = PLVStaff;
if (typeof module !== "undefined") module.exports = PLVStaff;
