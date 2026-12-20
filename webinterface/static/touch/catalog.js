/* Touch song catalog (/touch/canciones): tabs, filter chips, search with the on-screen
   keyboard and favorites. Alpine.js 2 factory. Song titles and composers come from
   catalog.json or file names: they are only bound with x-text, never innerHTML. */
(function () {
  "use strict";

  var SHORT_GENRES = {
    "Tradicional e infantil": "Infantil",
    "Clásica": "Clásica",
    "Dibujos y películas": "Películas",
    "Actualidad y pop": "Pop",
    "Sin clasificar": "Otras"
  };
  var SHEET_TITLES = { genre: "Género", level: "Nivel", hands: "Manos" };
  var STAR = "★";

  /** Lower-case text without accents, so "fur elise" finds "Für Elise". */
  function fold(text) {
    return String(text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }

  function repeat(ch, n) { return n > 0 ? new Array(n + 1).join(ch) : ""; }

  function catalogPage(config) {
    var storeKey = "touchCatalog:" + config.profileId;
    var T = window.Touch;

    return {
      state: "loading",     // loading | ready | error
      songs: [],
      genres: config.genres,
      tab: "all",           // fav | all | course
      genre: null,
      level: null,
      hands: null,
      query: "",
      sheet: null,          // genre | level | hands while a filter sheet is open
      _scroll: 0,
      _scrollTimer: null,

      init: function () {
        this.load();
      },

      load: function () {
        var self = this;
        this.state = "loading";
        T.api("/touch/api/songs").then(function (res) {
          if (!res.ok) {
            if (res.data.error === "no_profile") { window.location.href = "/touch"; return; }
            self.state = "error";
            return;
          }
          var songs = res.data.songs || [];
          songs.forEach(function (s) { s._key = fold(s.title + " " + (s.composer || "")); });
          self.songs = songs;
          self.restore();
          self.state = "ready";
        });
      },

      // ---- remembered view (back from the practice screen lands in the same place)
      restore: function () {
        // Only when coming back from a song: a fresh visit opens on the default tab.
        var saved = null;
        if (/\/touch\/practica/.test(document.referrer || "")) {
          try { saved = JSON.parse(window.sessionStorage.getItem(storeKey) || "null"); } catch (e) { saved = null; }
        }
        if (saved && typeof saved === "object") {
          this.tab = saved.tab === "fav" || saved.tab === "course" ? saved.tab : "all";
          this.genre = this.presentGenres.indexOf(saved.genre) >= 0 ? saved.genre : null;
          this.level = [1, 2, 3, 4, 5].indexOf(saved.level) >= 0 ? saved.level : null;
          this.hands = saved.hands === 1 || saved.hands === 2 ? saved.hands : null;
          this.query = typeof saved.query === "string" ? saved.query.slice(0, 40) : "";
          this._scroll = Number(saved.scroll) || 0;
        } else {
          this.tab = this.songs.some(function (s) { return s.favorite; }) ? "fav" : "all";
        }
        if (this.tab === "course" && !this.hasCourse) this.tab = "all";
        var self = this;
        var top = this._scroll;
        this.$nextTick(function () { if (self.$refs.list) self.$refs.list.scrollTop = top; });
      },
      remember: function () {
        try {
          window.sessionStorage.setItem(storeKey, JSON.stringify({
            tab: this.tab, genre: this.genre, level: this.level, hands: this.hands,
            query: this.query, scroll: this._scroll
          }));
        } catch (e) { /* private mode */ }
      },
      rememberScroll: function () {
        var self = this;
        clearTimeout(this._scrollTimer);
        this._scrollTimer = setTimeout(function () {
          if (!self.$refs.list) return;
          self._scroll = self.$refs.list.scrollTop;
          self.remember();
        }, 150);
      },
      toTop: function () {
        this._scroll = 0;
        if (this.$refs.list) this.$refs.list.scrollTop = 0;
        this.remember();
      },

      // ---- what is on screen
      get hasCourse() {
        return this.songs.some(function (s) { return s.section === "curso"; });
      },
      get presentGenres() {
        var present = {};
        this.songs.forEach(function (s) { present[s.genre] = true; });
        return this.genres.filter(function (g) { return present[g]; });
      },
      get visible() {
        var tab = this.tab, genre = this.genre, level = this.level, hands = this.hands;
        var q = fold(this.query).trim();
        return this.songs.filter(function (s) {
          if (tab === "fav" && !s.favorite) return false;
          if (tab === "course" && s.section !== "curso") return false;
          if (genre && s.genre !== genre) return false;
          if (level && s.level !== level) return false;
          if (hands && s.hands !== hands) return false;
          return !q || s._key.indexOf(q) >= 0;
        });
      },
      hasFilters: function () { return !!(this.genre || this.level || this.hands || this.query); },
      emptyText: function () {
        if (this.query) return "No hay ninguna canción con «" + this.query + "».";
        if (this.hasFilters()) return "Ninguna canción con estos filtros.";
        if (this.tab === "fav") return "Aún no tienes favoritas. Toca ♡ en una canción.";
        return "Aún no hay canciones. Pide a un adulto que suba alguna.";
      },

      // ---- card helpers
      practiceUrl: function (s) { return "/touch/practica?song=" + encodeURIComponent(s.file); },
      subtitle: function (s) {
        var parts = [];
        if (s.section === "curso" && s.lesson) parts.push("Lección " + s.lesson);
        if (s.composer) parts.push(s.composer);
        return parts.join(" · ");
      },
      scoreText: function (s) {
        // Thousands with a dot, also for 4 digits ("1.450"), easier to read for a child.
        return s.best ? String(s.best).replace(/\B(?=(\d{3})+(?!\d))/g, ".") + " puntos" : "— sin jugar";
      },
      starsOn: function (n) { return repeat(STAR, n || 0); },
      starsOff: function (n) { return repeat(STAR, 5 - (n || 0)); },
      handsLabel: function (n) { return n === 1 ? "Una mano" : n === 2 ? "Dos manos" : ""; },
      shortGenre: function (g) { return SHORT_GENRES[g] || g; },

      // ---- actions
      setTab: function (tab) {
        if (this.tab === tab) return;
        this.tab = tab;
        this.toTop();
      },
      openSheet: function (name) { this.sheet = name; },
      sheetTitle: function () { return SHEET_TITLES[this.sheet] || ""; },
      pick: function (field, value) {
        this[field] = value;
        this.sheet = null;
        this.toTop();
      },
      clearFilters: function () {
        this.genre = this.level = this.hands = null;
        this.query = "";
        this.toTop();
      },
      search: function () {
        var self = this;
        T.requestText({ title: "Buscar canción", value: this.query, allowEmpty: true }).then(function (text) {
          if (text === null || text === undefined) return;
          self.query = text;
          self.toTop();
        });
      },
      clearSearch: function () {
        this.query = "";
        this.toTop();
      },
      toggleFavorite: function (s) {
        var want = !s.favorite;
        s.favorite = want;
        T.api("/touch/api/me/favorites", { song_name: s.file, favorite: want }).then(function (res) {
          if (res.ok) return;
          s.favorite = !want;
          if (res.data.error === "no_profile") { window.location.href = "/touch"; return; }
          T.toast(T.errorText(res.data.error));
        });
      }
    };
  }

  window.catalogPage = catalogPage;
})();
