/* Touch song catalog (/touch/canciones): tabs, filter chips, search with the on-screen
   keyboard and favorites. Alpine.js 2 factory. Song titles and composers come from
   catalog.json or file names: they are only bound with x-text, never innerHTML.

   Alpine 2 re-evaluates every binding of the component on any change of its data, so
   anything that changes often (scroll offset, timers) lives in closure variables, and
   the filtered list is computed once per state change (refresh), not in a getter. */
(function () {
  "use strict";

  var SHORT_GENRES = {
    "Tradicional e infantil": "Infantil",
    "Clásica": "Clásica",
    "Navidad": "Navidad",
    "Misterio": "Misterio",
    "Dibujos y películas": "Películas",
    "Actualidad y pop": "Pop",
    "Sin clasificar": "Otras"
  };
  var SHEET_TITLES = { genre: "Género", level: "Nivel", hands: "Manos", sort: "Orden" };
  var SORTS = [{ id: "level", name: "Por nivel" }, { id: "title", name: "De la A a la Z" },
    { id: "added", name: "Últimas añadidas" }];
  var STAR = "★";

  /** Lower-case text without accents, so "fur elise" finds "Für Elise". */
  function fold(text) {
    return String(text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }

  function repeat(ch, n) { return n > 0 ? new Array(n + 1).join(ch) : ""; }

  /** Songs shown for a view: {tab, genre, level, hands, query}. Songs need a _key (fold). */
  function filterSongs(songs, view) {
    var q = fold(view.query).trim();
    return songs.filter(function (s) {
      if (view.tab === "fav" && !s.favorite) return false;
      if (view.tab === "course" && s.section !== "curso") return false;
      if (view.genre && s.genre !== view.genre) return false;
      if (view.level && s.level !== view.level) return false;
      if (view.hands && s.hands !== view.hands) return false;
      return !q || s._key.indexOf(q) >= 0;
    });
  }

  /** Songs in the chosen order; "level" is the one they come in. The course keeps its lessons in order. */
  function sortSongs(songs, sort, tab) {
    if (tab === "course" || (sort !== "title" && sort !== "added")) return songs;
    var compare = new Intl.Collator("es", { numeric: true, sensitivity: "base" }).compare;
    return songs.slice().sort(function (a, b) {
      return (sort === "added" ? (b.added || 0) - (a.added || 0) : 0) || compare(a.title, b.title);
    });
  }

  /** Message for an empty list, naming the tab and every active filter. */
  function emptyMessage(view, totalSongs) {
    var parts = [];
    if (view.query) parts.push("con «" + view.query + "»");
    if (view.genre) parts.push(view.genre === "Sin clasificar" ? "sin clasificar" : "de «" + view.genre + "»");
    if (view.level) parts.push("de nivel " + STAR + " " + view.level);
    if (view.hands) parts.push(view.hands === 1 ? "a una mano" : "a dos manos");
    var noun = view.tab === "fav" ? "Ninguna favorita" : view.tab === "course" ? "Ninguna lección" : "Ninguna canción";
    if (parts.length) return noun + " " + parts.join(" ") + ".";
    if (view.tab === "fav") return "Aún no tienes favoritas. Toca ♡ en una canción.";
    if (view.tab === "course" && totalSongs > 0) return "Aún no hay lecciones.";
    return "Aún no hay canciones. Pide a un adulto que suba alguna.";
  }

  /** Course progress of a card: "done" (passed = at least 2 stars; ✓ and stars), "next"
      (the recommended lesson, «Siguiente») or "" (anything else). Nothing is ever locked. */
  function lessonState(s, nextLesson) {
    if (!s || s.section !== "curso") return "";
    if (s.lesson_stars >= 2) return "done";
    return nextLesson && s.file === nextLesson ? "next" : "";
  }

  function catalogPage(config) {
    var storeKey = "touchCatalog:" + config.profileId;
    var sortKey = "touchCatalogSort:" + config.profileId;   // kept for the next days too
    var T = window.Touch;
    // Non-reactive: written on every scroll event, so kept out of Alpine's data.
    var scrollTop = 0;
    var scrollTimer = null;
    var asked = 0;          // number of the last request to listen; older answers are ignored
    var endTimer = null;

    return {
      state: "loading",     // loading | ready | error
      songs: [],
      visible: [],          // filterSongs(songs, view), refreshed by refresh()
      hasCourse: false,
      nextLesson: null,     // file of the recommended course lesson, from /touch/api/songs
      presentGenres: [],
      genres: config.genres,
      tab: "all",           // fav | all | course
      genre: null,
      level: null,
      hands: null,
      query: "",
      sort: "level",        // level | title | added
      sorts: SORTS,
      sheet: null,          // genre | level | hands | sort while a filter sheet is open

      listening: null,      // file of the song that sounds on the piano

      init: function () {
        var self = this;
        try { this.sort = this.validSort(window.localStorage.getItem(sortKey)); } catch (e) { /* private mode */ }
        this.load();
        // Leaving the list, also into a song, ends it. keepalive: sent although the page goes.
        window.addEventListener("pagehide", function () {
          if (!self.listening) return;
          self.quiet();
          fetch("/touch/api/preview", { method: "POST", credentials: "same-origin", keepalive: true,
            headers: { "Content-Type": "application/json" }, body: JSON.stringify({ song: null }) });
        });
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
          var present = {};
          songs.forEach(function (s) {
            s._key = fold(s.title + " " + (s.composer || ""));
            present[s.genre] = true;
          });
          self.presentGenres = self.genres.filter(function (g) { return present[g]; });
          self.hasCourse = songs.some(function (s) { return s.section === "curso"; });
          self.nextLesson = res.data.next_lesson || null;
          self.songs = songs;
          self.restore();
          self.refresh();
          self.state = "ready";
          self.$nextTick(function () { if (self.$refs.list) self.$refs.list.scrollTop = scrollTop; });
        });
      },

      view: function () {
        return { tab: this.tab, genre: this.genre, level: this.level, hands: this.hands, query: this.query };
      },
      refresh: function () {
        this.visible = sortSongs(filterSongs(this.songs, this.view()), this.sort, this.tab);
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
          scrollTop = Number(saved.scroll) || 0;
        } else {
          this.tab = this.songs.some(function (s) { return s.favorite; }) ? "fav" : "all";
        }
        if (this.tab === "course" && !this.hasCourse) this.tab = "all";
      },
      remember: function () {
        try {
          var data = this.view();
          data.scroll = scrollTop;
          window.sessionStorage.setItem(storeKey, JSON.stringify(data));
        } catch (e) { /* private mode */ }
      },
      rememberScroll: function (list) {
        // Called on every scroll event with the list element ($event.currentTarget):
        // touches no reactive data and does not resolve $refs (which walks the DOM in Alpine 2).
        var self = this;
        clearTimeout(scrollTimer);
        scrollTimer = setTimeout(function () {
          if (!list) return;
          scrollTop = list.scrollTop;
          self.remember();
        }, 150);
      },
      /** After a change of tab, filter or search: recompute the list and go to the top. */
      changed: function () {
        this.refresh();
        scrollTop = 0;
        if (this.$refs.list) this.$refs.list.scrollTop = 0;
        this.remember();
      },

      // ---- what is on screen
      hasFilters: function () { return !!(this.genre || this.level || this.hands || this.query); },
      emptyText: function () { return emptyMessage(this.view(), this.songs.length); },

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
      lessonState: function (s) { return lessonState(s, this.nextLesson); },
      lessonStarsOn: function (s) { return repeat(STAR, s.lesson_stars || 0); },
      lessonStarsOff: function (s) { return repeat(STAR, 3 - (s.lesson_stars || 0)); },
      lessonLabel: function (s) {
        var n = s.lesson_stars || 0;
        return "Lección superada con " + n + (n === 1 ? " estrella" : " estrellas");
      },
      starsOn: function (n) { return repeat(STAR, n || 0); },
      starsOff: function (n) { return repeat(STAR, 5 - (n || 0)); },
      handsLabel: function (n) { return n === 1 ? "Una mano" : n === 2 ? "Dos manos" : ""; },
      shortGenre: function (g) { return SHORT_GENRES[g] || g; },

      // ---- actions
      quiet: function () {
        asked++;
        clearTimeout(endTimer);
        this.listening = null;
      },
      /** Play a song on the piano without leaving the list; again, or another one, stops it. */
      listen: function (s) {
        var self = this;
        var again = this.listening === s.file;
        this.quiet();
        var turn = asked;
        if (!again) this.listening = s.file;
        T.api("/touch/api/preview", { song: again ? null : s.file }).then(function (res) {
          if (turn !== asked) return;
          if (!res.ok) { self.quiet(); T.toast(T.errorText(res.data.error)); return; }
          if (!again) endTimer = setTimeout(function () { self.quiet(); }, res.data.seconds * 1000 + 500);
        });
      },
      setTab: function (tab) {
        if (this.tab === tab) return;
        this.tab = tab;
        this.changed();
      },
      openSheet: function (name) { this.sheet = name; },
      sheetTitle: function () { return SHEET_TITLES[this.sheet] || ""; },
      pick: function (field, value) {
        this[field] = value;
        this.sheet = null;
        this.changed();
      },
      validSort: function (id) {
        return SORTS.some(function (s) { return s.id === id; }) ? id : "level";
      },
      pickSort: function (id) {
        try { window.localStorage.setItem(sortKey, id); } catch (e) { /* private mode */ }
        this.pick("sort", id);
      },
      clearFilters: function () {
        this.genre = this.level = this.hands = null;
        this.query = "";
        this.changed();
      },
      search: function () {
        var self = this;
        T.requestText({ title: "Buscar canción", value: this.query, allowEmpty: true }).then(function (text) {
          if (text === null || text === undefined) return;
          self.query = text;
          self.changed();
        });
      },
      clearSearch: function () {
        this.query = "";
        this.changed();
      },
      toggleFavorite: function (s) {
        var self = this;
        var want = !s.favorite;
        s.favorite = want;
        if (this.tab === "fav") this.refresh();
        T.api("/touch/api/me/favorites", { song_name: s.file, favorite: want }).then(function (res) {
          if (res.ok) return;
          s.favorite = !want;
          if (self.tab === "fav") self.refresh();
          if (res.data.error === "no_profile") { window.location.href = "/touch"; return; }
          T.toast(T.errorText(res.data.error));
        });
      }
    };
  }

  var api = { catalogPage: catalogPage, filterSongs: filterSongs, sortSongs: sortSongs, emptyMessage: emptyMessage, fold: fold,
    lessonState: lessonState };
  if (typeof window !== "undefined") window.catalogPage = catalogPage;
  if (typeof module !== "undefined") module.exports = api;
})();
