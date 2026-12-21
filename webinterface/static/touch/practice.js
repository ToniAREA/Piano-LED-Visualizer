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
  var NO_START_MS = 3000;        // after EMPEZAR, the engine must be running within this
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

  /** "1 nota", "3 notas": the count with the singular or plural word. */
  function countText(n, one, many) {
    n = Number(n) || 0;
    return n + " " + (n === 1 ? one : many);
  }

  /** "Toda la canción" or "Del 12 % al 80 %" for start/end percentages. */
  function rangeText(start, end) {
    start = Number(start) || 0;
    end = end === undefined || end === null ? 100 : Number(end);
    if (start <= 0 && end >= 100) return "Toda la canción";
    return "Del " + Math.round(start) + " % al " + Math.round(end) + " %";
  }

  /** A course lesson counts as passed when played in full and with all its hands: mode 0
      («Esperar mis notas»), >= 2 stars, the whole song (start <= 0, end >= 100), and
      hands «Ambas» (0) — or «Derecha» (1) for a one-handed lesson (catalog hands == 1).
      run: {lesson, lessonHands, practice, hands, start, end, stars}. */
  function lessonPassed(run) {
    if (!run || run.lesson !== true || run.practice !== 0 || !(run.stars >= 2)) return false;
    if (!(Number(run.start) <= 0 && Number(run.end) >= 100)) return false;
    return run.hands === 0 || (run.lessonHands === 1 && run.hands === 1);
  }

  // The live view (practice_live.js, loaded first in the page; required under node).
  var Live = typeof window !== "undefined" && window.PLVPracticeLive
    ? window.PLVPracticeLive : require("./practice_live.js");
  var createLive = Live.createLive, stars = Live.stars, mistakesTotal = Live.mistakesTotal,
    formatScore = Live.formatScore;
  // ?debug=1 keeps the rAF timing of each run in window.__plvFps.
  var DEBUG = typeof location !== "undefined" && /[?&]debug=1(&|$)/.test(location.search);

  function practicePage(config) {
    var T = window.Touch;
    // Non-reactive: polled values and timers stay out of Alpine's data (Alpine 2
    // re-evaluates every binding of the component on any data change).
    var running = false;        // the engine is playing this song (last known)
    var song = null;            // /touch/api/song_notes payload
    var live = null;            // createLive() for song: strip, keyboard and effects
    var best = 0;               // the profile's best score for this song, before playing
    var pollTimer = null;
    var queue = Promise.resolve();
    var loadStarted = 0;
    var seenRunning = false;
    var begunAt = 0;            // when the live view began polling a run
    var idleTimer = null;
    var notesReady = Promise.resolve();  // settles when song_notes has answered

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
        // The setup (and so EMPEZAR) waits for this: the live view is built once, with
        // the song it has at the first start.
        notesReady = T.api(config.notesUrl + "?song=" + encodeURIComponent(config.song)).then(function (res) {
          if (!res.ok) return;  // not fatal: the engine still plays, without the staff
          song = res.data;
          self.lengthText = durationText(song.duration);
        }, function () { /* same: no staff */ });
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
        Promise.all([this.refreshStatus(), notesReady]).then(function () {
          if (self.phase === "loading") self.phase = "setup";
        });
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
          // learn_midi returns at the natural end of the song with is_started_midi still
          // set, and start_learning_song would then do nothing: clear it first (the
          // thread is known to be gone, busy was false).
          self.setting("stop_learning_song");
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
              { noteNames: self.noteNames, handColors: before.hand_colors || {}, debug: DEBUG });
          }
          live.prepare(self.noteNames);
          live.begin(before, { practice: self.practice, hands: self.hands, tempo: self.tempo,
            future: self.futureNotes });
          begunAt = Date.now();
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
            live.update(st);
            if (st.running) seenRunning = true;
            running = !!st.running;
            // The engine stops at the end of the song (without loop), or from elsewhere
            // (another screen, an error): then back to the controls without a summary.
            if (seenRunning && !st.running) {
              if ((st.idx || 0) >= (st.end_idx || 0) - 3) { self.finished(st); return; }
              T.toast("La canción se ha parado.");
              self.stop();
              return;
            }
            // Never started (the engine ignored start_learning_song): do not hang here.
            if (!seenRunning && !st.running && !st.busy && Date.now() - begunAt > NO_START_MS) {
              T.toast("La canción se ha parado.");
              self.stop();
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
        if (DEBUG) window.__plvFps = live.stats();   // ?debug=1: rAF timing of the run
        var waited = st.practice === 0;
        // The range as the engine has it now (the page copy can be stale); page state as fallback.
        var startPoint = st.start_point === undefined ? this.startPoint : Number(st.start_point) || 0;
        var endPoint = st.end_point === undefined ? this.endPoint : Number(st.end_point);
        var misses = mistakesTotal(st);
        var hits = live.sectionNotes();
        this.score = st.score || 0;
        this.sumWaited = waited;
        this.sumHits = hits;
        this.sumMisses = misses;
        this.sumStars = stars(hits, waited ? misses : 0);
        this.sumScore = this.score;
        this.sumRecord = waited && this.score > 0 && this.score > best;
        this.phase = "summary";
        // Course progress (✓ in the catalog): silent on failure, the summary is unchanged.
        if (lessonPassed({ lesson: config.lesson, lessonHands: config.lessonHands, practice: st.practice,
          hands: st.hands, start: startPoint, end: endPoint, stars: this.sumStars })) {
          T.api("/touch/api/me/lesson", { song: config.song, stars: this.sumStars })
            .then(function () {}, function () {});
        }
        // The engine leaves is_started_midi set at the natural end: clear it, or the next
        // start (and Marcar / Toda la canción, via restart_learning) would misbehave.
        this.setting("stop_learning_song");
        this.waitIdle();
      },

      /** ■ Parar, or the engine stopped by itself mid-song: stop it and go back to the
          controls (no summary). */
      stop: function () {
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
        this.phase = "review";
        requestAnimationFrame(function () { if (live) live.review(); });
      },
      backToSummary: function () { this.phase = "summary"; },
      drag: function (type, e) {
        if (live && this.phase === "review") live.drag(type, e.clientX);
      },
      sumDetailText: function () {
        return countText(this.sumHits, "nota", "notas") + " · " + countText(this.sumMisses, "fallo", "fallos");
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
              T.toast("El piano no se ha parado. Espera un momento y prueba otra vez.");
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

  var exported = Object.assign({ practicePage: practicePage, settingUrl: settingUrl,
    clampTempo: clampTempo, stepTempo: stepTempo, durationText: durationText,
    rangeText: rangeText, countText: countText, lessonPassed: lessonPassed }, Live);
  if (typeof window !== "undefined") {
    window.practicePage = practicePage;
    window.PLVPractice = exported;
  }
  if (typeof module !== "undefined") module.exports = exported;
})();
