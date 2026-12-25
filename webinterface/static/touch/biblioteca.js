/* The library page for a computer (/biblioteca). Alpine 2.7: x-data="libraryPage(config)".
   The songs sound in this browser (Web Audio), never on the piano. */
(function () {
  "use strict";

  var UPLOAD_MAX = 5 * 1024 * 1024;
  var AHEAD = 0.6;            // seconds of notes handed to the audio clock in advance
  var MAX_NOTE = 4;           // a piano string dies out

  function stars(n) { return n ? new Array(n + 1).join("★") : ""; }

  /** Songs in the order of a column; missing values always last, ties by title. */
  function sorted(songs, key, down) {
    var compare = new Intl.Collator("es", { numeric: true, sensitivity: "base" }).compare;
    function value(s) { return key === "lesson" && s.section !== "curso" ? null : s[key]; }
    return songs.slice().sort(function (a, b) {
      var x = value(a), y = value(b);
      var noX = x === null || x === undefined || x === "", noY = y === null || y === undefined || y === "";
      if (noX !== noY) return noX ? 1 : -1;
      var d = noX ? 0 : typeof x === "number" ? x - y : compare(x, y);
      return (down ? -d : d) || compare(a.title, b.title);
    });
  }

  /** What to send for one song: only the fields that change. form values are strings;
      "" means «No cambiar» for the choices, "none" removes the value. */
  function changes(song, form, single) {
    var out = {};
    function put(key, value) { if (value !== (song[key] === undefined ? null : song[key])) out[key] = value; }
    if (single) {
      if (form.title.trim()) put("title", form.title.trim());
      put("composer", form.composer.trim() || null);
    }
    if (form.genre) put("genre", form.genre);
    if (form.section) put("section", form.section);
    if (form.level) put("level", form.level === "none" ? null : Number(form.level));
    if (form.hands) put("hands", form.hands === "none" ? null : Number(form.hands));
    if (single && form.section === "curso") put("lesson", Number(form.lesson) || null);
    return out;
  }

  /** The recording for a note (MIDI number): there is one every three semitones, La0 to Do8. */
  function sampleOf(note) {
    var midi = 21 + 3 * Math.max(0, Math.min(29, Math.round((note - 21) / 3)));
    return { midi: midi, name: { 0: "C", 3: "Ds", 6: "Fs", 9: "A" }[midi % 12] + (Math.floor(midi / 12) - 1) };
  }

  /** A real piano (static/touch/piano): load(notes), play(notes, from), stop(), position().
      A recording that cannot be loaded is replaced by a synthetic sound. */
  function createPlayer() {
    var ctx = null, out = null, timer = 0, notes = [], next = 0, startedAt = 0, from = 0;
    var recordings = {};      // name -> AudioBuffer, or null when it failed

    function load(list) {
      var wanted = {};
      list.forEach(function (n) { wanted[sampleOf(n.n).name] = true; });
      return Promise.all(Object.keys(wanted).map(function (name) {
        if (recordings[name]) return null;
        return fetch("/static/touch/piano/" + name + ".mp3").then(function (r) {
          if (!r.ok) throw new Error(name);
          return r.arrayBuffer();
        }).then(function (data) { return ctx.decodeAudioData(data); })
          .then(function (buffer) { recordings[name] = buffer; }, function () { recordings[name] = null; });
      }));
    }

    function strike(n, when) {
      var sample = sampleOf(n.n), buffer = recordings[sample.name];
      if (!buffer) { synthetic(n, when); return; }
      var source = ctx.createBufferSource(), gain = ctx.createGain(), end = when + n.d;
      source.buffer = buffer;
      source.playbackRate.value = Math.pow(2, (n.n - sample.midi) / 12);
      gain.gain.setValueAtTime(0.15 + 0.75 * Math.pow((n.v || 80) / 127, 1.5), when);
      if (n.n < 90) gain.gain.setTargetAtTime(0, end, 0.12);   // the damper; the top strings have none
      source.connect(gain);
      gain.connect(out);
      source.start(when);
      source.stop(end + (n.n < 90 ? 1 : 3));
    }

    function synthetic(n, when) {
      var f = 440 * Math.pow(2, (n.n - 69) / 12), length = Math.min(n.d, MAX_NOTE);
      var gain = ctx.createGain();
      gain.gain.setValueAtTime(0.0001, when);
      gain.gain.exponentialRampToValueAtTime(0.22, when + 0.008);
      gain.gain.exponentialRampToValueAtTime(0.22 * Math.pow(0.35, length) + 0.0002, when + 0.01 + length);
      gain.gain.exponentialRampToValueAtTime(0.0001, when + 0.2 + length);
      gain.connect(out);
      var osc = ctx.createOscillator();
      osc.type = "triangle";
      osc.frequency.value = f;
      osc.connect(gain);
      osc.start(when);
      osc.stop(when + 0.25 + length);
    }

    function position() { return ctx && timer ? Math.max(0, from + ctx.currentTime - startedAt) : from; }

    function feed() {
      var until = position() + AHEAD;
      while (next < notes.length && notes[next].t < until) {
        strike(notes[next], Math.max(ctx.currentTime, startedAt + notes[next].t - from));
        next++;
      }
    }

    function stop() {
      if (!timer) return;
      from = position();
      clearInterval(timer);
      timer = 0;
      out.gain.setTargetAtTime(0, ctx.currentTime, 0.02);   // also what was already handed over
      setTimeout(out.disconnect.bind(out), 150);
    }

    return {
      /** Call from the click itself: browsers only allow sound after one. */
      wake: function () {
        if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
        ctx.resume();
      },
      load: load,
      play: function (list, at) {
        stop();
        notes = list;
        from = at;
        next = 0;
        while (next < notes.length && notes[next].t < at - 0.01) next++;
        out = ctx.createGain();
        var limiter = ctx.createDynamicsCompressor();   // big chords do not crackle
        out.connect(limiter);
        limiter.connect(ctx.destination);
        startedAt = ctx.currentTime + 0.05;
        timer = setInterval(feed, 100);
        feed();
      },
      stop: stop,
      position: position,
    };
  }

  function libraryPage(config) {
    var T = window.Touch;
    var player = createPlayer(), notes = [], ticker = 0, asked = 0;

    function decorate(s, on) {
      s._key = T.foldText(s.title + " " + (s.composer || "") + " " + s.file);
      s._stars = stars(s.level);
      s._hands = s.hands === 1 ? "Una" : s.hands === 2 ? "Dos" : "";
      s._lesson = s.section === "curso" ? (s.lesson ? "Lección " + s.lesson : "Curso") : "";
      s._on = !!on;
      return s;
    }

    function plural(n) { return n === 1 ? "1 canción" : n + " canciones"; }

    return {
      ready: false,
      state: "loading",        // loading | ready | error
      genres: config.genres,
      songs: [], visible: [],
      picked: [],              // file names
      query: "", genre: "", section: "",
      sort: "title", down: false,
      form: { title: "", composer: "", genre: "", section: "", level: "", hands: "", lesson: "" },
      work: "",                // what is being done; nothing else starts meanwhile
      dropping: false,
      playing: null, playingTitle: "", paused: false, position: 0, length: 0,

      init: function () {
        window.addEventListener("pin-request", function () {   // the PIN is typed on the keyboard
          if (document.activeElement) document.activeElement.blur();
        });
        T.adminPageInit(this, this.load);
      },

      load: function () {
        var self = this;
        this.state = "loading";
        return T.adminGet("/touch/api/admin/songs").then(function (res) {
          if (!res.ok) { self.state = "error"; return; }
          self.songs = res.data.songs.map(function (s) { return decorate(s, self.picked.indexOf(s.file) >= 0); });
          self.state = "ready";
          self.refresh();
          self.choose(self.picked);
        });
      },

      refresh: function () {
        var q = T.foldText(this.query).trim(), self = this;
        this.visible = sorted(this.songs.filter(function (s) {
          return (!self.genre || s.genre === self.genre) && (!self.section || s.section === self.section) &&
            (!q || s._key.indexOf(q) >= 0);
        }), this.sort, this.down);
      },
      sortBy: function (key) {
        this.down = this.sort === key ? !this.down : false;
        this.sort = key;
        this.refresh();
      },
      arrow: function (key) { return this.sort === key ? (this.down ? "▼" : "▲") : ""; },
      ariaSort: function (key) { return this.sort === key ? (this.down ? "descending" : "ascending") : "none"; },
      countText: function () {
        if (this.state !== "ready") return "";
        var all = this.songs.length;
        return this.visible.length === all ? plural(all) : plural(this.visible.length) + " de " + all;
      },

      // ---- choosing songs
      choose: function (files) {
        var chosen = [];
        this.songs.forEach(function (s) {
          s._on = files.indexOf(s.file) >= 0;
          if (s._on) chosen.push(s);
        });
        this.picked = chosen.map(function (s) { return s.file; });
        var one = chosen.length === 1 ? chosen[0] : null;
        this.form = one ? {
          title: one.title, composer: one.composer || "", genre: one.genre, section: one.section,
          level: one.level ? String(one.level) : "none", hands: one.hands ? String(one.hands) : "none",
          lesson: one.lesson ? String(one.lesson) : ""
        } : { title: "", composer: "", genre: "", section: "", level: "", hands: "", lesson: "" };
      },
      toggle: function (s) {
        this.choose(s._on ? this.picked.filter(function (f) { return f !== s.file; }) : this.picked.concat(s.file));
      },
      pickOne: function (s, e) {
        if (e.metaKey || e.ctrlKey) this.toggle(s);
        else this.choose(this.picked.length === 1 && s._on ? [] : [s.file]);
      },
      allPicked: function () {
        return this.visible.length > 0 && this.visible.every(function (s) { return s._on; });
      },
      pickAll: function (on) { this.choose(on ? this.visible.map(function (s) { return s.file; }) : []); },

      /** Run job(item) one after another, showing the progress. Resolves {done, error, item};
          stops when the PIN is refused, else goes on and keeps the first error. */
      each: function (label, items, job) {
        var self = this, result = { done: 0, error: null, item: null };
        function step(i) {
          if (i >= items.length) return Promise.resolve();
          self.work = label + (items.length > 1 ? " " + (i + 1) + " de " + items.length : "") + "…";
          return job(items[i]).then(function (res) {
            if (res.ok) result.done++;
            else if (!result.error) { result.error = res.status === 413 ? "too_large" : res.data.error; result.item = items[i]; }
            return !res.ok && res.data.error === "cancelled" ? null : step(i + 1);
          });
        }
        return step(0).then(function () { self.work = ""; return result; });
      },
      report: function (result, done, name) {
        if (!result.error) T.toast(done);
        else if (result.error !== "cancelled") T.toast((name ? name + ": " : "") + T.errorText(result.error));
      },

      save: function () {
        if (this.work) return;
        var self = this, single = this.picked.length === 1, jobs = [];
        if (single && !this.form.title.trim()) { T.toast("Escribe un título"); return; }
        this.songs.forEach(function (s) {
          if (!s._on) return;
          var fields = changes(s, self.form, single);
          if (Object.keys(fields).length) jobs.push({ song: s.file, fields: fields });
        });
        if (!jobs.length) { T.toast("No hay nada que cambiar"); return; }
        this.each("Guardando", jobs, function (job) {
          return T.adminCall("/touch/api/admin/songs/update", job);
        }).then(function (r) {
          self.report(r, single ? "Cambios guardados" : plural(r.done) + ": cambios guardados");
          return self.load();
        });
      },

      remove: function () {
        if (this.work) return;
        var self = this, files = this.picked.slice();
        T.confirmAsk({
          title: files.length === 1 ? "¿Borrar la canción?" : "¿Borrar " + files.length + " canciones?",
          text: (files.length === 1 ? "Se borrará «" + this.form.title + "»" : "Se borrarán") +
            " del piano, con las puntuaciones y favoritas de todos. No se puede deshacer.",
          okLabel: "Borrar", danger: true
        }).then(function (yes) {
          if (!yes) return;
          if (files.indexOf(self.playing) >= 0) self.stop();
          self.each("Borrando", files, function (f) {
            return T.adminCall("/touch/api/admin/songs/delete", { song: f });
          }).then(function (r) {
            self.report(r, files.length === 1 ? "Canción borrada" : plural(r.done) + " borradas", r.item);
            return self.load();
          });
        });
      },

      download: function () {
        var files = this.picked.slice();
        this.fetchFile("Preparando la descarga…", "/touch/api/admin/songs/download", { songs: files },
          files.length === 1 ? files[0] : "canciones.zip");
      },
      backup: function () {
        var d = new Date(), two = function (n) { return ("0" + n).slice(-2); };
        this.fetchFile("Preparando la copia…", "/touch/api/admin/backup", {},
          "piano-led-" + d.getFullYear() + "-" + two(d.getMonth() + 1) + "-" + two(d.getDate()) + ".zip");
      },
      /** POST and save the answer as a file. */
      fetchFile: function (work, path, body, name) {
        if (this.work) return;
        var self = this;
        this.work = work;
        T.adminRequest(function () {
          return fetch(path, {
            method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body)
          }).then(function (r) {
            return (r.ok ? r.blob() : r.json()).then(function (data) { return { ok: r.ok, status: r.status, data: data }; });
          }).catch(function () { return { ok: false, status: 0, data: { error: "network" } }; });
        }).then(function (res) {
          self.work = "";
          if (!res.ok) { if (res.data.error !== "cancelled") T.toast(T.errorText(res.data.error)); return; }
          var a = document.createElement("a");
          a.href = URL.createObjectURL(res.data);
          a.download = name;
          a.click();
          setTimeout(function () { URL.revokeObjectURL(a.href); }, 60000);
        });
      },

      // ---- upload
      pickFiles: function (input) {
        var files = Array.prototype.slice.call(input.files);
        input.value = "";
        this.upload(files);
      },
      drop: function (e) {
        this.dropping = false;
        if (this.ready) this.upload(Array.prototype.slice.call(e.dataTransfer.files));
      },
      upload: function (files) {
        if (!files.length || this.work) return;
        var self = this, added = [];
        this.each("Subiendo", files, function (file) {
          if (file.size > UPLOAD_MAX) return Promise.resolve({ ok: false, status: 400, data: { error: "too_large" } });
          return T.adminUpload("/touch/api/admin/songs/upload", file).then(function (res) {
            if (res.ok) added.push(res.data.song);
            return res;
          });
        }).then(function (r) {
          self.report(r, r.done === 1 ? "Canción subida" : plural(r.done) + " subidas", r.item && r.item.name);
          if (added.length) { self.query = ""; self.genre = ""; self.section = ""; self.picked = added; }
          return self.load();
        }).then(function () {
          if (!added.length) return;
          self.$nextTick(function () {
            var row = self.$refs.table.querySelector("tr.picked");
            if (row) row.scrollIntoView({ block: "center" });
          });
        });
      },

      // ---- listening in this browser
      play: function (s) {
        if (this.playing === s.file) { this.stop(); return; }
        this.stop();
        player.wake();
        var self = this, turn = ++asked;
        this.playing = s.file;
        this.playingTitle = s.title;
        T.api("/touch/api/song_notes?song=" + encodeURIComponent(s.file)).then(function (res) {
          if (turn !== asked) return;      // another song, or stopped meanwhile
          if (!res.ok) { self.stop(); T.toast(T.errorText(res.data.error)); return; }
          return player.load(res.data.notes).then(function () {
            if (turn !== asked) return;
            notes = res.data.notes;
            self.length = Math.ceil(res.data.duration * 10) / 10;
            player.play(notes, 0);
            ticker = setInterval(function () {
              if (self.paused) return;
              self.position = Math.min(self.length, player.position());
              if (player.position() > self.length + 0.5) self.stop();
            }, 250);
          });
        });
      },
      pause: function () {
        if (!ticker) return;
        this.paused = !this.paused;
        if (this.paused) player.stop(); else player.play(notes, this.position);
      },
      seek: function (t) {
        if (!ticker) return;
        this.position = t;
        this.paused = false;
        player.play(notes, t);
      },
      stop: function () {
        asked++;
        player.stop();
        clearInterval(ticker);
        ticker = 0;
        this.playing = null;
        this.paused = false;
        this.position = 0;
        this.length = 0;
      },
      clock: function (s) {
        s = Math.floor(s);
        return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2);
      },

      onKey: function (e) {
        if (e.key === "Escape" && !e.defaultPrevented && !this.work) this.choose([]);
      },
      /** Play here: this tablet or computer becomes the screen of the piano. The adult session ends. */
      playHere: function (file) {
        this.stop();
        T.api("/touch/api/admin/logout", {}).then(function () {
          window.location.href = "/touch" + (file ? "?cancion=" + encodeURIComponent(file) : "");
        });
      },
      leave: function () {
        this.stop();
        T.api("/touch/api/admin/logout", {}).then(function () { window.location.reload(); });  // asks for the PIN
      }
    };
  }

  if (typeof window !== "undefined") window.libraryPage = libraryPage;
  if (typeof module !== "undefined") module.exports = { sorted: sorted, changes: changes, sampleOf: sampleOf, libraryPage: libraryPage };
})();
