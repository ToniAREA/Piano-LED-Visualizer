/* Music player (/touch/reproductor): the piano plays all the songs, a genre or a list. The queue
   lives in the server (lib/jukebox.py), so the music goes on when this page is closed.

   Alpine 2 re-evaluates every row on any change of its data: the progress is written to the DOM
   directly, and the polled state only touches the data when something else changed. */
(function () {
  "use strict";

  var POLL_MS = 1000;

  /** What can be chosen: all the songs, each genre and each list. */
  function sourcesOf(songs, genres, lists) {
    var free = songs.filter(function (s) { return !s.lesson; });
    return lists.map(function (l) {
      return { key: "list:" + l.id, kind: "list", value: l.id, name: l.name, count: l.songs.length };
    }).concat([{ key: "all", kind: "all", value: null, name: "Todas", count: free.length }], genres.map(function (g) {
      return { key: "genre:" + g, kind: "genre", value: g, name: g,
        count: free.filter(function (s) { return s.genre === g; }).length };
    }));
  }

  function songsOf(source, songs, lists) {
    if (!source) return [];
    if (source.kind === "list") {
      var list = lists.filter(function (l) { return l.id === source.value; })[0], by = {};
      songs.forEach(function (s) { by[s.file] = s; });
      return (list ? list.songs : []).map(function (f) { return by[f]; }).filter(Boolean);
    }
    return songs.filter(function (s) { return !s.lesson && (source.kind === "all" || s.genre === source.value); });
  }

  function playerPage(config) {
    var T = window.Touch;
    var timer = null;
    var queue = Promise.resolve();     // the taps, one after another
    var turn = 0;                      // a state asked before the last tap is old

    return {
      state: "loading",
      songs: [], genres: [], lists: [],
      sources: [], picked: "all", visible: [],
      adding: null,                    // the song whose lists are being chosen
      playing: null, paused: false, shuffle: false, repeat: true,
      volume: config.volume || 40,

      init: function () { this.load(); this.poll(); },
      load: function () {
        var self = this;
        this.state = "loading";
        return T.api("/touch/api/player/songs").then(function (res) {
          if (!res.ok) { self.state = "error"; return; }
          self.songs = res.data.songs;
          self.genres = res.data.genres;
          self.setLists(res.data.lists);
          self.state = "ready";
        });
      },
      setLists: function (lists) {
        this.lists = lists;
        this.sources = sourcesOf(this.songs, this.genres, lists);
        if (!this.source()) this.picked = "all";
        this.visible = songsOf(this.source(), this.songs, lists);
      },

      // ------------------------------------------------------------ what is chosen
      source: function () {
        var key = this.picked;
        return this.sources.filter(function (s) { return s.key === key; })[0];
      },
      pick: function (key) {
        this.picked = key;
        this.visible = songsOf(this.source(), this.songs, this.lists);
        if (this.$refs && this.$refs.list) this.$refs.list.scrollTop = 0;
      },
      isList: function () { return this.picked.indexOf("list:") === 0; },
      listId: function () { return this.isList() ? this.source().value : null; },

      // ------------------------------------------------------------ playing
      poll: function () {
        var self = this, asked = turn;
        clearTimeout(timer);
        T.api("/touch/api/player").then(function (res) {
          if (res.ok && asked === turn) self.show(res.data.now);
          timer = setTimeout(function () { self.poll(); }, POLL_MS);
        });
      },
      show: function (now) {
        var song = now ? now.song : null, paused = !!(now && now.paused);
        if (this.playing !== song) this.playing = song;
        if (this.paused !== paused) this.paused = paused;
        if (now && this.shuffle !== now.shuffle) this.shuffle = now.shuffle;
        if (now && this.repeat !== now.repeat) this.repeat = now.repeat;
        var bar = this.$refs && this.$refs.done;
        if (bar) bar.style.transform = "scaleX(" + (now && now.seconds ? Math.min(1, now.position / now.seconds) : 0) + ")";
      },
      command: function (body) {
        var self = this;
        turn++;
        queue = queue.then(function () { return T.api("/touch/api/player", body); }).then(function (res) {
          turn++;
          if (res.ok) { self.show(res.data.now); return; }
          if (res.data.error !== "not_playing") T.toast(T.errorText(res.data.error));
          self.poll();
        });
        return queue;
      },
      send: function (action) { return this.command({ action: action }); },
      play: function (file) {
        var s = this.source();
        return this.command({ action: "play", source: { kind: s.kind, value: s.value }, song: file,
          shuffle: this.shuffle, repeat: this.repeat });
      },
      toggle: function () { return this.playing ? this.send(this.paused ? "resume" : "pause") : this.play(null); },
      turn: function (what) {
        this[what] = !this[what];
        if (this.playing) this.command({ action: what, on: this[what] });
      },
      nowTitle: function () {
        var file = this.playing;
        if (!file) return "Elige qué escuchar";
        var s = this.songs.filter(function (x) { return x.file === file; })[0];
        return s ? s.title : file;
      },
      volumeBy: function (delta) {
        var self = this, before = this.volume, next = Math.max(10, Math.min(100, before + delta));
        if (next === before) return;
        this.volume = next;
        T.api("/touch/api/practice/volume", { volume: next }).then(function (res) {
          if (res.ok) return;
          self.volume = before;
          T.toast(T.errorText(res.data.error));
        });
      },

      // ------------------------------------------------------------ lists
      has: function (list) { return !!this.adding && list.songs.indexOf(this.adding.file) >= 0; },
      change: function (body) {
        var self = this;
        return T.api("/touch/api/playlists", body).then(function (res) {
          if (res.ok) self.setLists(res.data.lists); else T.toast(T.errorText(res.data.error));
          return res;
        });
      },
      setIn: function (id, file, on) { return this.change({ action: on ? "add" : "remove", id: id, song: file }); },
      nameList: function (title, value, id) {
        var self = this;
        return T.requestText({ title: title, value: value }).then(function (name) {
          if (!name) return null;
          var body = { action: "save", name: name };
          if (id) body.id = id;
          return self.change(body).then(function (res) { return res.ok ? res.data.id : null; });
        });
      },
      /** A new list; from the «+» of a song, with that song in it. */
      newList: function (file) {
        var self = this;
        this.adding = null;            // the keyboard goes on top
        return this.nameList("Nombre de la lista", "").then(function (id) {
          if (!id) return;
          if (file) return self.setIn(id, file, true).then(function (res) { if (res.ok) T.toast("Lista creada con esa canción"); });
          self.pick("list:" + id);
        });
      },
      renameList: function () { return this.nameList("Nombre de la lista", this.source().name, this.listId()); },
      deleteList: function () {
        var self = this, id = this.listId();
        T.confirmAsk({ title: "¿Borrar esta lista?", text: "Las canciones no se borran.", okLabel: "Borrar", danger: true })
          .then(function (yes) { if (yes) self.change({ action: "delete", id: id }); });
      }
    };
  }

  if (typeof window !== "undefined") window.playerPage = playerPage;
  if (typeof module !== "undefined") module.exports = { playerPage: playerPage, sourcesOf: sourcesOf, songsOf: songsOf };
})();
