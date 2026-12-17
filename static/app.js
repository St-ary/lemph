/* Lemph — search frontend (vanilla JS, no dependencies). */
(function () {
  "use strict";

  var SRC_ICONS = {
    book: '<path d="M2.5 4.2c2.1-.6 4.1-.3 5.5.8 1.4-1.1 3.4-1.4 5.5-.8v8.4c-2.1-.6-4.1-.3-5.5.8-1.4-1.1-3.4-1.4-5.5-.8V4.2Z"/><path d="M8 5v8.4"/>',
    paper: '<path d="M4 2.5h5l3 3v8H4v-11Z"/><path d="M9 2.5v3h3"/><path d="M6 8h4M6 10.4h4"/>',
    terminal: '<rect x="2" y="3" width="12" height="10" rx="2"/><path d="m5 6.4 2.2 1.8L5 10M8.5 10.2h2.7"/>',
    spark: '<path d="M8 2.2c.5 2.9 1.9 4.3 4.8 4.8-2.9.5-4.3 1.9-4.8 4.8-.5-2.9-1.9-4.3-4.8-4.8C6.1 6.5 7.5 5.1 8 2.2Z"/><path d="M12.3 10.4c.2 1.2.8 1.8 2 2-1.2.2-1.8.8-2 2-.2-1.2-.8-1.8-2-2 1.2-.2 1.8-.8 2-2Z"/>',
    triangle: '<path d="M8 2.6 14 13H2L8 2.6Z"/>',
    cloud: '<path d="M4.6 12.5h7.1a2.7 2.7 0 0 0 .5-5.4A4.1 4.1 0 0 0 4.3 6.4a3.1 3.1 0 0 0 .3 6.1Z"/>',
    code: '<path d="m5.5 5-3 3 3 3M10.5 5l3 3-3 3M9 3.5 7 12.5"/>',
    stack: '<path d="M8 2.5 13.5 5 8 7.5 2.5 5 8 2.5Z"/><path d="m2.5 8 5.5 2.5L13.5 8M2.5 10.8 8 13.3l5.5-2.5"/>',
    box: '<path d="M8 1.8 13.7 4.8v6.4L8 14l-5.7-2.8V4.8L8 1.8Z"/><path d="M2.3 4.8 8 7.5l5.7-2.7M8 7.5V14"/>',
    container: '<rect x="2.5" y="5" width="11" height="8" rx="1.2"/><path d="M2.5 8.2h11M5.5 5V3.5h5V5M5 11.2h.01M8 11.2h.01M11 11.2h.01"/>',
    chat: '<path d="M3 3.5h10v7H7.5L4.5 13v-2.5H3v-7Z"/><path d="M5.5 6.2h5M5.5 8.2h3.2"/>',
    play: '<rect x="2" y="3" width="12" height="10" rx="2.5"/><path d="m6.4 5.7 4.2 2.3-4.2 2.3V5.7Z" fill="currentColor" stroke="none"/>',
    pen: '<path d="m10.8 2.8 2.4 2.4-7.6 7.6-3 .6.6-3 7.6-7.6Z"/><path d="m9.2 4.4 2.4 2.4"/>',
    news: '<rect x="2" y="3" width="12" height="10" rx="1.4"/><path d="M5 6h6M5 8.4h6M5 10.8h3.5"/>',
    bag: '<path d="M3.2 5.4h9.6l.8 8H2.4l.8-8Z"/><path d="M5.5 5.4a2.5 2.5 0 0 1 5 0"/>',
    globe: '<circle cx="8" cy="8" r="5.7"/><path d="M2.5 8h11M8 2.3c1.8 1.6 2.7 3.5 2.7 5.7S9.8 12.1 8 13.7C6.2 12.1 5.3 10.2 5.3 8S6.2 3.9 8 2.3Z"/>',
    trophy: '<path d="M5 2.5h6v3.2a3 3 0 0 1-6 0V2.5Z"/><path d="M5 4H3.2v.8A2.2 2.2 0 0 0 5.4 7M11 4h1.8v.8A2.2 2.2 0 0 1 10.6 7M8 8.7v2.4M5.8 13.5h4.4M6.6 11.1h2.8"/>',
    utensils: '<path d="M5.2 2.2v4.2a1.5 1.5 0 0 1-3 0V2.2M3.7 2.2v11.6M10.2 2.2c1.5.5 2.3 1.7 2.3 3.5 0 1.4-.6 2.4-1.6 3v5.1M10.2 2.2v6.5"/>',
    palette: '<path d="M8 2.2a5.8 5.8 0 1 0 0 11.6h1.1a1.2 1.2 0 0 0 .7-2.2 1.2 1.2 0 0 1 .7-2.2h1.4a2 2 0 0 0 1.9-2A5.8 5.8 0 0 0 8 2.2Z"/><circle cx="5.3" cy="6.2" r=".6" fill="currentColor" stroke="none"/><circle cx="7.6" cy="4.7" r=".6" fill="currentColor" stroke="none"/><circle cx="10.2" cy="5.7" r=".6" fill="currentColor" stroke="none"/>',
    gamepad: '<path d="M4.4 5.2h7.2a3.2 3.2 0 0 1 3.1 4l-.8 3a1.7 1.7 0 0 1-3 .5l-1-1.2H6.1l-1 1.2a1.7 1.7 0 0 1-3-.5l-.8-3a3.2 3.2 0 0 1 3.1-4Z"/><path d="M5.2 7.4v2M4.2 8.4h2M10.6 7.8h.01M12 9h.01"/>',
    tv: '<rect x="2" y="4.4" width="12" height="8.2" rx="1.6"/><path d="m5.4 2.4 2.6 2 2.6-2M6 14.2h4"/>'
  };

  var UI = {
    playSmall: '<svg viewBox="0 0 16 16" width="12" height="12" fill="currentColor" aria-hidden="true"><path d="M5 3.2v9.6c0 .5.6.8 1 .5l7-4.8c.4-.3.4-.8 0-1.1l-7-4.8c-.4-.3-1 0-1 .6Z"/></svg>',
    playBig: '<svg viewBox="0 0 16 16" width="19" height="19" fill="currentColor" aria-hidden="true"><path d="M5 3.2v9.6c0 .5.6.8 1 .5l7-4.8c.4-.3.4-.8 0-1.1l-7-4.8c-.4-.3-1 0-1 .6Z"/></svg>',
    doc: '<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 2.5h5.2l3.3 3.3v7.7h-8.5v-11Z"/><path d="M8.7 2.5v3.3h3.3M5.7 8h4.1M5.7 10.3h4.1"/></svg>',
    external: '<svg viewBox="0 0 16 16" width="11" height="11" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6.2 3.6h6.2v6.2M12.4 3.6 5.2 10.8"/></svg>',
    searchSmall: '<svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="8.6" cy="8.6" r="5.4"/><path d="m12.8 12.8 4 4"/></svg>',
    chevronLeft: '<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.8 3.5 5.3 8l4.5 4.5"/></svg>',
    chevronRight: '<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6.2 3.5 10.7 8l-4.5 4.5"/></svg>'
  };

  var TABS = ["all", "images", "videos"];
  var DEFAULT_EXAMPLES = ["weather London", "best laptop", "15% of 80", "python tutorial", "amazon", "healthy recipes", "walmart", "machine learning", "space exploration", "new movies"];

  var ESC_MAP = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) { return ESC_MAP[c]; });
  }
  function $(id) { return document.getElementById(id); }
  function on(el, ev, fn, opts) { if (el) el.addEventListener(ev, fn, opts); }

  var nf = new Intl.NumberFormat("en-US");
  var nfCompact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });

  function fmtInt(n) { return nf.format(Number(n) || 0); }
  function fmtCompact(n) {
    n = Number(n) || 0;
    if (Math.abs(n) < 1000) return nf.format(n);
    return nfCompact.format(n).replace(/\.0([KMBT])$/, "$1");
  }
  function parseDate(iso) {
    if (!iso) return null;
    var d = new Date(iso);
    return isNaN(d.getTime()) ? null : d;
  }
  function timeAgo(iso) {
    var d = parseDate(iso);
    if (!d) return "";
    var s = Math.max(0, (Date.now() - d.getTime()) / 1000);
    if (s < 45) return "just now";
    var m = s / 60;
    if (m < 60) return Math.floor(m) + "m ago";
    var h = m / 60;
    if (h < 24) return Math.floor(h) + "h ago";
    var days = h / 24;
    if (days < 30) return Math.floor(days) + "d ago";
    var months = days / 30.44;
    if (months < 12) return Math.floor(months) + "mo ago";
    return Math.floor(days / 365.25) + "y ago";
  }
  function fmtShortDate(iso) {
    var d = parseDate(iso);
    if (!d) return "";
    var now = new Date();
    var opts = { month: "short", day: "numeric" };
    if (d.getFullYear() !== now.getFullYear()) opts.year = "numeric";
    return d.toLocaleDateString("en-US", opts);
  }
  function fmtDateSmart(iso) {
    var d = parseDate(iso);
    if (!d) return "";
    var ageDays = (Date.now() - d.getTime()) / 86400000;
    if (ageDays >= 0 && ageDays < 14) return timeAgo(iso);
    return fmtShortDate(iso);
  }
  function fmtFullDate(iso) {
    var d = parseDate(iso);
    if (!d) return "";
    return d.toLocaleString("en-US", { year: "numeric", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short" });
  }
  function safeHttpUrl(raw) {
    try {
      var u = new URL(String(raw || ""));
      if (u.protocol === "http:" || u.protocol === "https:") return u.href;
    } catch (err) { /* ignore */ }
    return "";
  }
  function displayUrlPath(raw) {
    var safe = safeHttpUrl(raw);
    if (!safe) return String(raw || "");
    try {
      var u = new URL(safe);
      var host = u.hostname.replace(/^www\./, "");
      var parts = u.pathname.split("/").filter(Boolean).slice(0, 4).map(function (p) {
        try { return decodeURIComponent(p); } catch (err) { return p; }
      });
      var out = host + (parts.length ? " › " + parts.join(" › ") : "");
      if (out.length > 88) out = out.slice(0, 86) + "…";
      return out;
    } catch (err) {
      return safe;
    }
  }
  function humanizeSlug(slug) {
    return String(slug || "").replace(/[-_]+/g, " ").replace(/\b\w/g, function (c) { return c.toUpperCase(); });
  }

  // ───────────────────────── State & elements ─────────────────────────

  var state = {
    stats: null,
    sourceMap: new Map(),
    view: "home",
    q: "",
    tab: "all",
    source: null,
    sort: "relevance",
    page: 0,
    searchSeq: 0,
    searchController: null,
    lastData: null,
    statsPollTimer: null,
    docSeq: 0,
    encryptedPrivate: false,
    privateKey: null
  };

  var els = {};

  function cacheEls() {
    [
      "siteHeader", "headerSearchForm", "headerSearchInput", "headerClear", "headerSuggest", "themeToggle", "footerThemeBtn",
      "homeView", "heroSearchForm", "heroSearchInput", "heroClear", "heroSuggest", "homeSearchBtn", "feelingCuriousBtn", "exampleRow", "restoreBanner",
      "resultsView", "tabsBar", "resultTabs", "resultsTitle", "resultsMeta", "sortControl", "sortSelect", "activeFilter", "relaxedNote", "didYouMean", "relatedSearches",
      "searchError", "searchErrorText", "retrySearchBtn", "resultsSkeleton", "resultsList", "pagination", "facetAll", "facetAllCount", "facetList",
            "browserView", "searchUrlTemplate", "copySearchUrlBtn", "copySearchUrlNote",
      "docDialog", "docSource", "docClose", "docBody", "docLoading", "docContent", "docVideoWrap", "docVideo", "docVideoHelp", "docImageWrap", "docImage", "docTitle", "docUrl",
      "docChips", "docSummary", "docActions", "docCommentsWrap", "docComments", "docTags", "docTextLabel", "docText", "docMetaWrap", "docMeta", "docError"
    ].forEach(function (id) { els[id] = $(id); });
  }

  function getSource(slug) {
    var s = state.sourceMap.get(slug);
    if (s) return s;
    return { slug: slug, name: humanizeSlug(slug), category: "", icon: "book", description: "" };
  }

  function sourceFavicon(slug) {
    var info = getSource(slug);
    var icon = SRC_ICONS[info.icon] ? info.icon : "book";
    var safeSlug = String(info.slug || "unknown").replace(/[^a-z0-9_-]/gi, "");
    return '<span class="res-fav src-' + safeSlug + '" aria-hidden="true">' +
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">' + SRC_ICONS[icon] + "</svg></span>";
  }

  function formatMetrics(source, metrics) {
    if (!metrics || typeof metrics !== "object") return [];
    var out = [];
    function add(text, title) { out.push({ text: text, title: title || text }); }
    function n(key) { return Number(metrics[key]) || 0; }
    if (metrics.points != null) add(fmtCompact(n("points")) + " points", fmtInt(n("points")) + " points");
    if (metrics.upvotes != null) add(fmtCompact(n("upvotes")) + " upvotes", fmtInt(n("upvotes")) + " upvotes");
    if (metrics.stars != null) add("★ " + fmtCompact(n("stars")), fmtInt(n("stars")) + " stars");
    if (metrics.forks != null) add(fmtCompact(n("forks")) + " forks", fmtInt(n("forks")) + " forks");
    if (metrics.views != null) add(fmtCompact(n("views")) + " views", fmtInt(n("views")) + " views");
    if (metrics.answers != null) add(fmtCompact(n("answers")) + " answers", fmtInt(n("answers")) + " answers");
    if (metrics.score != null && source === "stackoverflow") add("score " + fmtCompact(n("score")), "score " + fmtInt(n("score")));
    if (metrics.monthlyDownloads != null) add(fmtCompact(n("monthlyDownloads")) + "/mo", fmtInt(n("monthlyDownloads")) + " monthly downloads");
    if (metrics.downloads != null) add(fmtCompact(n("downloads")) + " downloads", fmtInt(n("downloads")) + " downloads");
    if (metrics.pulls != null) add(fmtCompact(n("pulls")) + " pulls", fmtInt(n("pulls")) + " pulls");
    if (metrics.likes != null) add(fmtCompact(n("likes")) + " likes", fmtInt(n("likes")) + " likes");
    if (metrics.reactions != null) add(fmtCompact(n("reactions")) + " reactions", fmtInt(n("reactions")) + " reactions");
    if (metrics.comments != null) add(fmtCompact(n("comments")) + " comments", fmtInt(n("comments")) + " comments");
    if (metrics.minutes != null && source === "devto") add(n("minutes") + " min read", n("minutes") + " minute read");
    if (metrics.words != null && (source === "wikipedia" || source === "wikivoyage")) add(fmtCompact(n("words")) + " words", fmtInt(n("words")) + " words");
    if (metrics.rating != null) add("★ " + Number(metrics.rating).toFixed(1), Number(metrics.rating).toFixed(1) + " / 10");
    if (metrics.metascore != null) add(n("metascore") + "/100", "Metacritic score " + n("metascore") + "/100");
    if (metrics.recommendations != null && metrics.recommendations > 0) add(fmtCompact(n("recommendations")) + " reviews", fmtInt(n("recommendations")) + " Steam recommendations");
    if (metrics.price != null && !isNaN(Number(metrics.price))) add(Number(metrics.price) === 0 ? "Free" : "$" + Number(metrics.price).toFixed(2), "Price: " + metrics.price);
    return out.slice(0, 3);
  }

  // ───────────────────────── Stats ─────────────────────────

  async function loadStats() {
    try {
      var res = await fetch("/api/stats", { cache: "no-store", headers: { Accept: "application/json" } });
      if (!res.ok) throw new Error("Stats request failed (" + res.status + ")");
      applyStats(await res.json());
    } catch (err) {
      if (els.restoreBanner) {
        els.restoreBanner.hidden = false;
        els.restoreBanner.textContent = "Could not load the index. Is the Lemph service running?";
      }
    }
  }

  function applyStats(data) {
    var wasRestoring = !!(state.stats && state.stats.restoring);
    state.stats = data;
    state.sourceMap = new Map((data.sources || []).map(function (s) { return [s.slug, s]; }));
    if (data.restoring) {
      scheduleStatsPoll();
    } else if (wasRestoring) {
      if (state.view === "home") renderHome();
      if (state.view === "results" && (!state.lastData || !state.lastData.total)) executeSearch();
    }
  }

  function scheduleStatsPoll() {
    if (state.statsPollTimer) return;
    state.statsPollTimer = setTimeout(function () {
      state.statsPollTimer = null;
      loadStats();
    }, 2500);
  }

  function renderRestoreBanner() {
    var stats = state.stats;
    if (!stats || !els.restoreBanner) return;
    if (stats.restoring) {
      els.restoreBanner.hidden = false;
      els.restoreBanner.textContent = stats.restoringMessage || "The search index is being rebuilt. Results will appear in a moment.";
    } else if (!stats.documents) {
      els.restoreBanner.hidden = false;
      els.restoreBanner.textContent = "No documents are indexed yet.";
    } else {
      els.restoreBanner.hidden = true;
    }
  }

  function exampleTerms(limit) {
    var terms = (state.stats && state.stats.examples && state.stats.examples.length) ? state.stats.examples : DEFAULT_EXAMPLES;
    return terms.slice(0, limit || 8);
  }

  function renderHome() {
    if (els.exampleRow) {
      var html = '<span class="examples-label">Try</span>' + exampleTerms(8).map(function (term) {
        return '<button type="button" class="text-link" data-example="' + esc(term) + '">' + esc(term) + "</button>";
      }).join("");
      els.exampleRow.innerHTML = html;
    }
    renderRestoreBanner();
  }

  // ───────────────────────── Search & render ─────────────────────────

  function syncInputs(q) {
    var value = q || "";
    if (els.heroSearchInput) els.heroSearchInput.value = value;
    if (els.headerSearchInput) els.headerSearchInput.value = value;
    syncClearButtons();
  }

  function syncClearButtons() {
    if (els.heroClear && els.heroSearchInput) els.heroClear.hidden = !els.heroSearchInput.value;
    if (els.headerClear && els.headerSearchInput) els.headerClear.hidden = !els.headerSearchInput.value;
  }

  function setView(view) {
    state.view = view;
    document.body.dataset.view = view;
    els.homeView.hidden = view !== "home";
    els.resultsView.hidden = view !== "results";
    if (els.browserView) els.browserView.hidden = view !== "browser";
    if (view === "home") document.title = "Lemph";
    if (view === "browser") document.title = "Use Lemph in your browser";
  }

  function cancelSearch() {
    state.searchSeq += 1;
    if (state.searchController) {
      try { state.searchController.abort(); } catch (err) { /* ignore */ }
      state.searchController = null;
    }
  }

  function urlForState(q, tab, source, sort, page) {
    var params = new URLSearchParams();
    if (q) params.set("q", q);
    if (q && tab && tab !== "all") params.set("tab", tab);
    if (source) params.set("source", source);
    if (q && sort === "recent") params.set("sort", "recent");
    if (page > 0) params.set("page", String(page));
    if (state.encryptedPrivate) {
      if (!q && !source) return "/#private=1";
      params.set("private", "1");
      return "/search#" + params.toString();
    }
    var qs = params.toString();
    return "/search" + (qs ? "?" + qs : "");
  }

  function navigate(url, scroll) {
    history.pushState({}, "", url);
    handleRoute({ scroll: scroll !== false });
  }

  function submitSearch(term) {
    var q = String(term || "").trim().slice(0, 200);
    if (!q) {
      if (state.view === "home") { if (els.heroSearchInput) els.heroSearchInput.focus(); return; }
      navigate("/");
      return;
    }
    navigate(urlForState(q, "all", null, "relevance", 0));
  }

  function submitBrowse(slug) {
    if (!slug) { navigate("/"); return; }
    navigate("/search?source=" + encodeURIComponent(slug));
  }

  function setTab(tab) {
    if (TABS.indexOf(tab) === -1) tab = "all";
    if (!state.q) return;
    navigate(urlForState(state.q, tab, null, state.sort, 0));
  }

  function setSourceFilter(slug) {
    if (!state.q) {
      if (slug) submitBrowse(slug); else navigate("/");
      return;
    }
    navigate(urlForState(state.q, state.tab, slug || null, state.sort, 0));
  }

  function setSort(sort) {
    if (!state.q) return;
    navigate(urlForState(state.q, state.tab, state.source, sort === "recent" ? "recent" : "relevance", 0));
  }

  function goToPage(page) {
    navigate(urlForState(state.q, state.tab, state.source, state.sort, Math.max(0, page)));
  }

  function setupSuggest(form, input, menu, clearBtn) {
    if (!form || !input || !menu) return function () {};
    var items = [], active = -1, timer = null, seq = 0, controller = null, open = false;
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-expanded", "false");
    input.setAttribute("aria-controls", menu.id);

    function close() {
      open = false;
      active = -1;
      items = [];
      menu.hidden = true;
      menu.innerHTML = "";
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
    }
    function goToInput() {
      if (state.view === "home") {
        if (els.heroSearchInput && document.activeElement !== els.heroSearchInput) els.heroSearchInput.focus();
      } else if (els.headerSearchInput && document.activeElement !== els.headerSearchInput) {
        els.headerSearchInput.focus();
      }
    }
    function setActive(index) {
      active = index;
      Array.prototype.forEach.call(menu.children, function (el, idx) {
        el.classList.toggle("is-active", idx === active);
      });
      if (active >= 0 && menu.children[active]) {
        input.setAttribute("aria-activedescendant", menu.children[active].id);
        try { menu.children[active].scrollIntoView({ block: "nearest" }); } catch (err) { /* ignore */ }
      } else {
        input.removeAttribute("aria-activedescendant");
      }
    }
    function choose(index) {
      var item = items[index];
      if (!item) return;
      input.value = item.title;
      syncClearButtons();
      close();
      submitSearch(item.title);
    }
    function render(list) {
      items = list;
      active = -1;
      if (!list.length) { close(); return; }
      menu.innerHTML = list.map(function (item, idx) {
        return '<button type="button" class="suggest-item" role="option" id="' + menu.id + '-opt-' + idx + '" data-index="' + idx + '">' +
          '<span class="sug-icon" aria-hidden="true">' + UI.searchSmall + "</span>" +
          '<span class="sug-title">' + esc(item.title) + "</span>" +
          '<span class="sug-source">' + esc(item.sourceName || item.source) + "</span></button>";
      }).join("");
      menu.hidden = false;
      open = true;
      input.setAttribute("aria-expanded", "true");
    }
    async function fetchSuggestions() {
      var q = input.value.trim();
      var mine = ++seq;
      if (!q || state.encryptedPrivate) { close(); return; }
      if (controller) { try { controller.abort(); } catch (err) { /* ignore */ } }
      controller = new AbortController();
      try {
        var res = await fetch("/api/suggest?q=" + encodeURIComponent(q), { signal: controller.signal, headers: { Accept: "application/json" } });
        if (!res.ok) return;
        var data = await res.json();
        if (mine !== seq || input.value.trim() !== q || document.activeElement !== input) return;
        render(data.suggestions || []);
      } catch (err) {
        if (err && err.name === "AbortError") return;
      }
    }
    on(input, "input", function () {
      syncClearButtons();
      clearTimeout(timer);
      timer = setTimeout(fetchSuggestions, 110);
    });
    on(input, "keydown", function (e) {
      if (e.key === "ArrowDown") {
        if (!open || !items.length) return;
        e.preventDefault();
        setActive((active + 1) % items.length);
      } else if (e.key === "ArrowUp") {
        if (!open || !items.length) return;
        e.preventDefault();
        setActive((active - 1 + items.length) % items.length);
      } else if (e.key === "Enter") {
        if (open && active >= 0) {
          e.preventDefault();
          choose(active);
        } else {
          close();
        }
      } else if (e.key === "Escape") {
        if (open) {
          e.preventDefault();
          close();
        } else {
          input.blur();
        }
      }
    });
    on(input, "focus", function () {
      if (input.value.trim()) {
        clearTimeout(timer);
        timer = setTimeout(fetchSuggestions, 80);
      }
    });
    on(input, "blur", function () {
      setTimeout(function () { if (document.activeElement !== input) close(); }, 130);
    });
    on(menu, "mousedown", function (e) { e.preventDefault(); });
    on(menu, "click", function (e) {
      var btn = e.target.closest(".suggest-item");
      if (btn) choose(Number(btn.dataset.index));
    });
    if (clearBtn) {
      on(clearBtn, "mousedown", function (e) { e.preventDefault(); });
      on(clearBtn, "click", function () {
        input.value = "";
        syncClearButtons();
        seq += 1;
        close();
        input.focus();
        if (form === els.heroSearchForm) goToInput();
      });
    }
    return close;
  }

  function showSkeleton(show) {
    if (!els.resultsSkeleton) return;
    els.resultsSkeleton.hidden = !show;
    if (show) {
      els.resultsList.innerHTML = "";
      els.pagination.hidden = true;
      els.pagination.innerHTML = "";
      els.searchError.hidden = true;
      els.relaxedNote.hidden = true;
    }
  }

  var privateKeyPromise = null;
  function encodeBase64(bytes) {
    var binary = "";
    for (var i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]);
    return btoa(binary);
  }

  function getPrivateSearchKey() {
    if (state.privateKey) return Promise.resolve(state.privateKey);
    if (privateKeyPromise) return privateKeyPromise;
    if (!window.crypto || !window.crypto.subtle) {
      return Promise.reject(new Error("Encrypted private search needs WebCrypto in this browser."));
    }
    privateKeyPromise = fetch("/api/private/key", { cache: "no-store", headers: { Accept: "application/json" } })
      .then(function (res) {
        if (!res.ok) throw new Error("Private search key is unavailable.");
        return res.json();
      })
      .then(function (jwk) {
        return window.crypto.subtle.importKey("jwk", jwk, { name: "RSA-OAEP", hash: "SHA-256" }, false, ["encrypt"]);
      })
      .then(function (key) { state.privateKey = key; return key; })
      .catch(function (err) { privateKeyPromise = null; throw err; });
    return privateKeyPromise;
  }

  async function encryptedSearchRequest(params, signal) {
    var payload = {
      q: params.get("q") || "",
      tab: params.get("tab") || "all",
      source: params.get("source") || null,
      sort: params.get("sort") || "relevance",
      page: Number(params.get("page") || 0),
      limit: Number(params.get("limit") || 10)
    };
    var key = await getPrivateSearchKey();
    var encoded = new TextEncoder().encode(JSON.stringify(payload));
    var encrypted = await window.crypto.subtle.encrypt({ name: "RSA-OAEP" }, key, encoded);
    return fetch("/api/search/private?p=" + encodeURIComponent(encodeBase64(new Uint8Array(encrypted))), {
      signal: signal,
      cache: "no-store",
      headers: { Accept: "application/json" }
    });
  }

  async function executeSearch() {
    cancelSearch();
    var seq = state.searchSeq;
    var controller = new AbortController();
    state.searchController = controller;
    state.lastData = null;

    var q = state.q;
    var tab = state.tab;
    var source = state.source;
    var srcInfo = source ? getSource(source) : null;
    var browse = !q;

    if (els.tabsBar) els.tabsBar.hidden = browse;
    Array.prototype.forEach.call(document.querySelectorAll("#resultTabs .tab"), function (btn) {
      var active = btn.dataset.tab === tab;
      btn.classList.toggle("is-active", active);
      if (active) btn.setAttribute("aria-current", "page"); else btn.removeAttribute("aria-current");
    });
    if (els.resultsTitle) {
      if (browse && srcInfo) {
        els.resultsTitle.hidden = false;
        els.resultsTitle.textContent = "Browsing " + srcInfo.name;
      } else {
        els.resultsTitle.hidden = true;
        els.resultsTitle.textContent = "";
      }
    }
    if (els.resultsMeta) els.resultsMeta.textContent = browse ? "Loading…" : "Searching…";
    if (els.sortControl) els.sortControl.hidden = browse;
    if (els.activeFilter) { els.activeFilter.hidden = true; els.activeFilter.innerHTML = ""; }
    if (els.relaxedNote) els.relaxedNote.hidden = true;
    if (els.didYouMean) { els.didYouMean.hidden = true; els.didYouMean.innerHTML = ""; }
    if (els.relatedSearches) { els.relatedSearches.hidden = true; els.relatedSearches.innerHTML = ""; }
    if (els.searchError) els.searchError.hidden = true;
    if (els.sortSelect) els.sortSelect.value = state.sort === "recent" ? "recent" : "relevance";
    showSkeleton(true);

    var params = new URLSearchParams();
    if (q) params.set("q", q);
    if (q && tab && tab !== "all") params.set("tab", tab);
    if (source) params.set("source", source);
    if (q && state.sort === "recent") params.set("sort", "recent");
    if (state.page > 0) params.set("page", String(state.page));
    params.set("limit", state.tab === "images" ? "20" : "10");
    document.title = q ? q + " - Lemph" : (srcInfo ? srcInfo.name + " - Lemph" : "Lemph");

    try {
      var res = state.encryptedPrivate
        ? await encryptedSearchRequest(params, controller.signal)
        : await fetch("/api/search?" + params.toString(), { signal: controller.signal, headers: { Accept: "application/json" }, cache: "no-store" });
      var data = await res.json().catch(function () { return {}; });
      if (seq !== state.searchSeq) return;
      if (!res.ok) throw new Error(data.error || "Search failed (" + res.status + ")");
      state.lastData = data;
      if (typeof data.page === "number" && data.page !== state.page) state.page = data.page;
      showSkeleton(false);
      renderResults(data);
    } catch (err) {
      if (!err || err.name === "AbortError" || seq !== state.searchSeq) return;
      showSkeleton(false);
      renderSearchError(err.message || "Search failed.");
    } finally {
      if (state.searchController === controller) state.searchController = null;
    }
  }

  function renderSearchError(message) {
    if (els.resultsList) els.resultsList.innerHTML = "";
    if (els.pagination) { els.pagination.hidden = true; els.pagination.innerHTML = ""; }
    if (els.relaxedNote) els.relaxedNote.hidden = true;
    if (els.didYouMean) { els.didYouMean.hidden = true; els.didYouMean.innerHTML = ""; }
    if (els.relatedSearches) { els.relatedSearches.hidden = true; els.relatedSearches.innerHTML = ""; }
    if (els.searchError) {
      els.searchError.hidden = false;
      els.searchErrorText.textContent = message;
    }
    if (els.resultsMeta) els.resultsMeta.textContent = "Search failed";
  }

  // ───────────────────────── Daily instant answers ─────────────────────────

  var weatherReqSeq = 0;
  var UNIT_LOOKUP = {};
  function addUnits(aliases, cat, factor, label) {
    aliases.forEach(function (name) {
      UNIT_LOOKUP[name] = { cat: cat, factor: factor, label: label };
    });
  }
  addUnits(["mm", "millimeter", "millimeters", "millimetre", "millimetres"], "length", 0.001, "mm");
  addUnits(["cm", "centimeter", "centimeters", "centimetre", "centimetres"], "length", 0.01, "cm");
  addUnits(["m", "meter", "meters", "metre", "metres"], "length", 1, "m");
  addUnits(["km", "kilometer", "kilometers", "kilometre", "kilometres"], "length", 1000, "km");
  addUnits(["in", "inch", "inches"], "length", 0.0254, "inches");
  addUnits(["ft", "foot", "feet"], "length", 0.3048, "feet");
  addUnits(["yd", "yard", "yards"], "length", 0.9144, "yards");
  addUnits(["mi", "mile", "miles"], "length", 1609.344, "miles");
  addUnits(["nmi", "nautical mile", "nautical miles"], "length", 1852, "nautical miles");
  addUnits(["mg", "milligram", "milligrams"], "weight", 0.000001, "mg");
  addUnits(["g", "gram", "grams"], "weight", 0.001, "g");
  addUnits(["kg", "kilogram", "kilograms", "kilo", "kilos"], "weight", 1, "kg");
  addUnits(["oz", "ounce", "ounces"], "weight", 0.028349523125, "oz");
  addUnits(["lb", "lbs", "pound", "pounds"], "weight", 0.45359237, "pounds");
  addUnits(["st", "stone", "stones"], "weight", 6.35029318, "stone");
  addUnits(["t", "tonne", "tonnes", "metric ton", "metric tons"], "weight", 1000, "tonnes");
  addUnits(["ml", "milliliter", "milliliters", "millilitre", "millilitres"], "volume", 0.001, "ml");
  addUnits(["l", "liter", "liters", "litre", "litres"], "volume", 1, "liters");
  addUnits(["tsp", "teaspoon", "teaspoons"], "volume", 0.00492892159375, "tsp");
  addUnits(["tbsp", "tablespoon", "tablespoons"], "volume", 0.01478676478125, "tbsp");
  addUnits(["cup", "cups"], "volume", 0.2365882365, "cups");
  addUnits(["floz", "fl oz", "fluid ounce", "fluid ounces"], "volume", 0.0295735295625, "fl oz");
  addUnits(["pt", "pint", "pints"], "volume", 0.473176473, "pints");
  addUnits(["qt", "quart", "quarts"], "volume", 0.946352946, "quarts");
  addUnits(["gal", "gallon", "gallons"], "volume", 3.785411784, "gallons");
  addUnits(["s", "sec", "second", "seconds"], "time", 1, "seconds");
  addUnits(["min", "minute", "minutes"], "time", 60, "minutes");
  addUnits(["h", "hr", "hour", "hours"], "time", 3600, "hours");
  addUnits(["day", "days"], "time", 86400, "days");
  addUnits(["week", "weeks"], "time", 604800, "weeks");
  addUnits(["c", "celsius", "centigrade"], "temperature", null, "°C");
  addUnits(["f", "fahrenheit"], "temperature", null, "°F");
  addUnits(["k", "kelvin"], "temperature", null, "K");

  function fmtCalcNumber(n) {
    if (!isFinite(n)) return "";
    if (Math.abs(n) < 1e-12) return "0";
    if (Math.abs(n) >= 1e15 || Math.abs(n) < 1e-8) {
      return n.toExponential(6).replace(/\.?0+e/, "e");
    }
    var rounded = Math.round(n * 1e6) / 1e6;
    return rounded.toLocaleString("en-US", { maximumFractionDigits: 6 });
  }

  function unitLookup(raw) {
    var key = String(raw || "").toLowerCase().replace(/°/g, "").replace(/\./g, "").replace(/\s+/g, " ").trim();
    key = key.replace(/^degrees?\s+/, "").replace(/^deg\s+/, "");
    return UNIT_LOOKUP[key] || null;
  }

  function convertUnitValue(value, from, to) {
    if (from.cat === "temperature") {
      var celsius = from.label === "°F" ? (value - 32) * 5 / 9 : from.label === "K" ? value - 273.15 : value;
      return to.label === "°F" ? celsius * 9 / 5 + 32 : to.label === "K" ? celsius + 273.15 : celsius;
    }
    return value * from.factor / to.factor;
  }

  function parseUnitConversion(raw) {
    var text = String(raw || "").trim().replace(/[?!]+$/, "")
      .replace(/^(?:what is|convert|how much is|change)\s+/i, "")
      .replace(/\bfl\.?\s*oz\.?/gi, "fl oz").toLowerCase();
    var match = text.match(/^([+-]?(?:\d+(?:\.\d+)?|\.\d+))\s*([a-z°][a-z°\s\/]*?)\s+(?:to|in|into|as)\s+([a-z°][a-z°\s\/]*?)$/i);
    if (!match) return null;
    var from = unitLookup(match[2]);
    var to = unitLookup(match[3]);
    if (!from || !to || from.cat !== to.cat) return null;
    var input = parseFloat(match[1]);
    if (!isFinite(input)) return null;
    var output = convertUnitValue(input, from, to);
    if (!isFinite(output)) return null;
    return {
      kind: "conversion",
      label: "Unit conversion",
      value: fmtCalcNumber(output) + " " + to.label,
      detail: String(raw || "").trim() + "  ·  " + from.label + " to " + to.label
    };
  }

  function evalArithmetic(expr) {
    var tokens = [];
    var i = 0;
    while (i < expr.length) {
      var ch = expr[i];
      if (/\s/.test(ch)) { i += 1; continue; }
      if (/[0-9.]/.test(ch)) {
        var j = i;
        while (j < expr.length && /[0-9.]/.test(expr[j])) j += 1;
        var rawNum = expr.slice(i, j);
        if ((rawNum.match(/\./g) || []).length > 1) return null;
        var num = Number(rawNum);
        if (!isFinite(num)) return null;
        tokens.push({ type: "num", value: num });
        i = j;
      } else if ("+-*/^()%".indexOf(ch) !== -1) {
        tokens.push({ type: ch });
        i += 1;
      } else {
        return null;
      }
    }
    if (!tokens.length) return null;
    var pos = 0;
    function peek() { return tokens[pos] || null; }
    function consume(type) {
      if (peek() && peek().type === type) { pos += 1; return true; }
      return false;
    }
    function parseExpr() {
      var value = parseTerm();
      if (value === null) return null;
      while (peek() && (peek().type === "+" || peek().type === "-")) {
        var op = tokens[pos++].type;
        var right = parseTerm();
        if (right === null) return null;
        value = op === "+" ? value + right : value - right;
      }
      return value;
    }
    function parseTerm() {
      var value = parsePower();
      if (value === null) return null;
      while (peek() && (peek().type === "*" || peek().type === "/")) {
        var op = tokens[pos++].type;
        var right = parsePower();
        if (right === null) return null;
        if (op === "/") {
          if (right === 0) return null;
          value /= right;
        } else {
          value *= right;
        }
      }
      return value;
    }
    function parsePower() {
      var value = parseUnary();
      if (value === null) return null;
      if (consume("^")) {
        var right = parsePower();
        if (right === null || Math.abs(right) > 1000) return null;
        value = Math.pow(value, right);
      }
      return value;
    }
    function parseUnary() {
      if (consume("+")) return parseUnary();
      if (consume("-")) {
        var value = parseUnary();
        return value === null ? null : -value;
      }
      return parsePostfix();
    }
    function parsePostfix() {
      var value = parsePrimary();
      if (value === null) return null;
      while (consume("%")) value = value / 100;
      return value;
    }
    function parsePrimary() {
      var token = peek();
      if (!token) return null;
      if (token.type === "num") { pos += 1; return token.value; }
      if (token.type === "(") {
        pos += 1;
        var value = parseExpr();
        if (value === null || !consume(")")) return null;
        return value;
      }
      return null;
    }
    var result = parseExpr();
    if (result === null || pos !== tokens.length || !isFinite(result)) return null;
    return result;
  }

  function isDateOrPhoneLike(text) {
    return /^\d{4}-\d{1,2}-\d{1,2}$/.test(text)
      || /^\d{1,4}\/\d{1,2}\/\d{1,4}$/.test(text)
      || /^\d{4}-\d{1,2}$/.test(text)
      || /^\d{3,}-\d{3,}$/.test(text)
      || /^\+?\d{1,3}[-\s]\d{3,}[-\s]\d{3,}$/.test(text);
  }

  function computeInstant(raw) {
    var q = String(raw || "").trim();
    if (!q || q.length > 80) return null;
    var conversion = parseUnitConversion(q);
    if (conversion) return conversion;
    var cleaned = q.toLowerCase().replace(/[?]+$/, "")
      .replace(/^(?:what is|calculate|compute|solve|evaluate)\s+/i, "")
      .replace(/=\s*$/, "").trim();
    var match = cleaned.match(/^([0-9]+(?:\.[0-9]+)?)\s*%\s+of\s+([0-9][0-9,]*(?:\.[0-9]+)?)$/);
    if (match) {
      var pct = parseFloat(match[1]);
      var base = parseFloat(match[2].replace(/,/g, ""));
      return { kind: "calculator", label: "Calculator", value: fmtCalcNumber(base * pct / 100), detail: q };
    }
    match = cleaned.match(/^([0-9]+(?:\.[0-9]+)?)\s*%\s+off\s+([0-9][0-9,]*(?:\.[0-9]+)?)$/);
    if (match) {
      var off = parseFloat(match[1]);
      var amount = parseFloat(match[2].replace(/,/g, ""));
      return { kind: "calculator", label: "Calculator", value: fmtCalcNumber(amount * (1 - off / 100)), detail: q };
    }
    if (isDateOrPhoneLike(cleaned)) return null;
    if (!/[0-9]/.test(cleaned) || !/[+\-*/^×÷−]/.test(cleaned)) return null;
    if (!/^[0-9\s.,+\-*/^()%×÷−]+$/.test(cleaned)) return null;
    var expr = cleaned.replace(/×/g, "*").replace(/÷/g, "/").replace(/−/g, "-").replace(/,/g, "");
    var result = evalArithmetic(expr);
    if (result === null || !isFinite(result)) return null;
    return { kind: "calculator", label: "Calculator", value: fmtCalcNumber(result), detail: q };
  }

  function weatherEmoji(code) {
    if (code === 0) return "☀️";
    if (code === 1) return "🌤️";
    if (code === 2) return "⛅";
    if (code === 3) return "☁️";
    if (code === 45 || code === 48) return "🌫️";
    if (code >= 51 && code <= 57) return "🌦️";
    if (code >= 61 && code <= 67) return "🌧️";
    if (code >= 71 && code <= 77) return "❄️";
    if (code >= 80 && code <= 82) return "🌦️";
    if (code >= 85 && code <= 86) return "🌨️";
    if (code >= 95) return "⛈️";
    return "🌡️";
  }

  function weatherLocation(raw) {
    var q = String(raw || "").trim().replace(/[?!.]+$/, "").replace(/\s+/g, " ");
    if (!q || q.length > 80) return "";
    var match = q.match(/^(?:weather|forecast)\s+(?:for\s+|in\s+|at\s+)?(.+)$/i);
    if (match && match[1].trim()) return match[1].trim();
    match = q.match(/^(.+?)\s+(?:weather|forecast)$/i);
    if (match && match[1].trim()) return match[1].trim();
    return "";
  }

  function fmtTempC(value) {
    var n = Number(value);
    return isFinite(n) ? Math.round(n) + "°C" : "—";
  }
  function fmtTempF(value) {
    var n = Number(value);
    return isFinite(n) ? Math.round(n * 9 / 5 + 32) + "°F" : "—";
  }

  function renderWeatherHtml(w) {
    var cur = w.current || {};
    var loc = w.location || {};
    var place = [];
    [loc.name, loc.admin1, loc.country].forEach(function (part) {
      if (part && place.indexOf(part) === -1) place.push(part);
    });
    var days = (w.daily || []).map(function (day) {
      var date = day.date ? new Date(day.date + "T12:00:00") : null;
      var dayName = date && !isNaN(date.getTime()) ? date.toLocaleDateString("en-US", { weekday: "short" }) : day.date || "";
      var rain = day.precipitation != null ? day.precipitation + "% rain" : "";
      return '<div class="weather-day">' +
        '<span class="weather-day-name">' + esc(dayName) + "</span>" +
        '<span class="weather-day-icon" aria-hidden="true">' + weatherEmoji(day.code) + "</span>" +
        '<span class="weather-day-temp">' + esc(fmtTempC(day.high)) + " / " + esc(fmtTempC(day.low)) + "</span>" +
        '<span class="weather-day-rain">' + esc(rain) + "</span></div>";
    }).join("");
    var details = [];
    if (cur.condition) details.push(cur.condition);
    if (cur.feelsLike != null) details.push("Feels like " + fmtTempC(cur.feelsLike));
    if (cur.humidity != null) details.push("Humidity " + cur.humidity + "%");
    if (cur.wind != null) details.push("Wind " + cur.wind + " km/h");
    var source = w.source || {};
    var sourceUrl = safeHttpUrl(source.url || "https://open-meteo.com/");
    var sourceHtml = sourceUrl
      ? '<a href="' + esc(sourceUrl) + '" target="_blank" rel="noopener noreferrer">' + esc(source.name || "Open-Meteo") + "</a>"
      : esc(source.name || "Open-Meteo");
    return '<div class="weather-top"><div>' +
      '<div class="instant-label">Weather</div>' +
      '<div class="weather-place">' + esc(place.join(", ") || w.query || loc.name || "") + "</div></div>" +
      '<div class="weather-now"><span class="weather-icon" aria-hidden="true">' + weatherEmoji(cur.code) + "</span>" +
      '<span class="weather-temp">' + esc(fmtTempC(cur.temperature)) + "</span>" +
      '<span class="weather-temp-f">' + esc(fmtTempF(cur.temperature)) + "</span></div></div>" +
      '<div class="weather-condition">' + esc(details.join(" · ")) + "</div>" +
      (days ? '<div class="weather-days">' + days + "</div>" : "") +
      '<div class="weather-foot">Data from ' + sourceHtml + (loc.timezone ? " · " + esc(loc.timezone) : "") + "</div>";
  }

  function prependInstantCard(kind, html) {
    if (!els.resultsList) return null;
    var card = document.createElement("div");
    card.className = "instant-card instant-" + kind;
    card.innerHTML = html;
    els.resultsList.insertBefore(card, els.resultsList.firstChild);
    return card;
  }

  function renderWeatherCard(location) {
    var token = ++weatherReqSeq;
    var card = prependInstantCard("weather", '<div class="instant-loading">Loading weather for <strong>' + esc(location) + "</strong>…</div>");
    if (!card) return;
    fetch("/api/weather?q=" + encodeURIComponent(location), { headers: { Accept: "application/json" }, cache: "no-store" })
      .then(function (res) {
        return res.json().catch(function () { return {}; }).then(function (body) { return { ok: res.ok, body: body }; });
      })
      .then(function (out) {
        if (token !== weatherReqSeq || !card.parentNode) return;
        if (!out.ok || !out.body || !out.body.current) {
          card.innerHTML = '<div class="instant-error">' + esc((out.body && out.body.error) || "Weather is unavailable right now.") + "</div>";
          return;
        }
        card.innerHTML = renderWeatherHtml(out.body);
      })
      .catch(function () {
        if (token !== weatherReqSeq || !card.parentNode) return;
        card.innerHTML = '<div class="instant-error">Weather is unavailable right now. Check your connection and try again.</div>';
      });
  }

  function renderInstantAnswers(data) {
    var q = String(data.query || "").trim();
    var tab = data.tab || "all";
    var page = Number(data.page) || 0;
    if (!q || tab !== "all" || data.source || page !== 0) {
      weatherReqSeq += 1;
      return;
    }
    var location = weatherLocation(q);
    if (location) {
      if (state.encryptedPrivate) {
        weatherReqSeq += 1;
        return;
      }
      renderWeatherCard(location);
      return;
    }
    weatherReqSeq += 1;
    var instant = computeInstant(q);
    if (instant) {
      prependInstantCard("calc", '<div class="instant-label">' + esc(instant.label) + "</div>" +
        '<div class="instant-value">' + esc(instant.value) + "</div>" +
        '<div class="instant-detail">' + esc(instant.detail) + "</div>");
    }
  }

  function renderResults(data) {
    var q = data.query || "";
    var tab = data.tab || "all";
    var source = data.source || null;
    var browse = !!data.browse;
    var total = Number(data.total) || 0;
    var page = Number(data.page) || 0;
    var totalPages = Number(data.totalPages) || 0;
    var srcInfo = source ? getSource(source) : null;
    var secs = Math.max(0.01, (Number(data.tookMs) || 0) / 1000).toFixed(2);

    document.title = q ? q + " - Lemph" : (srcInfo ? srcInfo.name + " - Lemph" : "Lemph");

    if (els.tabsBar) els.tabsBar.hidden = browse;
    Array.prototype.forEach.call(document.querySelectorAll("#resultTabs .tab"), function (btn) {
      var active = btn.dataset.tab === tab;
      btn.classList.toggle("is-active", active);
      if (active) btn.setAttribute("aria-current", "page"); else btn.removeAttribute("aria-current");
    });
    if (els.resultsTitle) {
      if (browse && srcInfo) {
        els.resultsTitle.hidden = false;
        els.resultsTitle.textContent = "Browsing " + srcInfo.name;
      } else {
        els.resultsTitle.hidden = true;
        els.resultsTitle.textContent = "";
      }
    }
    if (els.sortControl) els.sortControl.hidden = browse;
    if (els.sortSelect) els.sortSelect.value = data.sort === "recent" ? "recent" : "relevance";

    if (els.resultsMeta) {
      if (browse) {
        els.resultsMeta.textContent = fmtInt(total) + " document" + (total === 1 ? "" : "s") + (srcInfo ? " in " + srcInfo.name : "") + " (" + secs + " seconds)";
      } else if (!total) {
        els.resultsMeta.textContent = "No results found for “" + q + "” (" + secs + " seconds)";
      } else {
        els.resultsMeta.textContent = "About " + fmtInt(total) + " result" + (total === 1 ? "" : "s") + " (" + secs + " seconds)";
      }
    }

    if (els.activeFilter) {
      if (source) {
        els.activeFilter.hidden = false;
        els.activeFilter.innerHTML = "<span>" + (browse ? "Browsing" : "Showing results from") + "</span>" +
          '<span class="filter-chip">' + esc(srcInfo ? srcInfo.name : source) +
          '<button class="filter-x" type="button" data-clear-source aria-label="Clear source filter">×</button></span>';
      } else {
        els.activeFilter.hidden = true;
        els.activeFilter.innerHTML = "";
      }
    }
    if (els.relaxedNote) {
      els.relaxedNote.hidden = !data.relaxed;
      if (data.relaxed) els.relaxedNote.textContent = "No page matched every word. Showing results for any word instead.";
    }

    if (!total || !(data.results || []).length) {
      els.resultsList.innerHTML = renderNoResults(q, source, srcInfo, tab);
    } else if (tab === "images") {
      els.resultsList.innerHTML = renderImageResults(data.results || []);
    } else {
      els.resultsList.innerHTML = data.results.map(renderResult).join("");
    }
    renderInstantAnswers(data);
    renderQuerySuggestions(data);
    renderPagination(page, totalPages);
  }

  function renderQuerySuggestions(data) {
    var q = data.query || "";
    var corrected = typeof data.correctedQuery === "string" ? data.correctedQuery.trim() : "";
    if (!corrected && typeof data.didYouMean === "string") corrected = data.didYouMean.trim();
    if (els.didYouMean) {
      if (q && corrected && corrected.toLowerCase() !== q.toLowerCase()) {
        els.didYouMean.hidden = false;
        els.didYouMean.innerHTML = data.showingCorrected
          ? 'Showing results for <button type="button" class="dym-link" data-search="' + esc(corrected) + '">' + esc(corrected) + "</button>."
          : 'Did you mean: <button type="button" class="dym-link" data-search="' + esc(corrected) + '">' + esc(corrected) + "</button>?";
      } else {
        els.didYouMean.hidden = true;
        els.didYouMean.innerHTML = "";
      }
    }
    if (els.relatedSearches) {
      var related = Array.isArray(data.relatedSearches) ? data.relatedSearches : [];
      var seen = {};
      var items = [];
      related.forEach(function (term) {
        var text = String(term == null ? "" : term).trim();
        var key = text.toLowerCase();
        if (!text || seen[key] || key === q.toLowerCase()) return;
        seen[key] = true;
        items.push(text);
      });
      if (items.length && !data.browse) {
        els.relatedSearches.hidden = false;
        els.relatedSearches.innerHTML = '<h2>Related searches</h2><div class="related-search-list">' +
          items.slice(0, 8).map(function (term) {
            return '<button type="button" class="related-search" data-search="' + esc(term) + '">' +
              '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><circle cx="7" cy="7" r="4.3"/><path d="m10.2 10.2 3.3 3.3"/></svg>' +
              "<span>" + esc(term) + "</span></button>";
          }).join("") + "</div>";
      } else {
        els.relatedSearches.hidden = true;
        els.relatedSearches.innerHTML = "";
      }
    }
  }

  function sampleExampleLinks(limit) {
    return exampleTerms(limit || 4).map(function (term) {
      return '<button type="button" class="text-link" data-example="' + esc(term) + '">' + esc(term) + "</button>";
    }).join("");
  }

  function renderNoResults(q, source, srcInfo, tab) {
    if (q) {
      var resetNeeded = !!(source || (tab && tab !== "all"));
      var actions = resetNeeded ? '<p><button type="button" class="btn-classic" data-reset-filters="1">See all results</button></p>' : "";
      return '<div class="no-results">' +
        "<p>Your search — <strong>“" + esc(q) + "”</strong> — did not match any documents" + (srcInfo ? " in " + esc(srcInfo.name) : "") + ".</p>" +
        "<p>Suggestions:</p><ul>" +
        "<li>Make sure all words are spelled correctly.</li>" +
        "<li>Try fewer or different keywords.</li>" +
        "<li>Try more general keywords, or remove quotes.</li>" +
        "<li>Try another tab or search with fewer words.</li></ul>" +
        actions +
        '<div class="example-links"><span>Try:</span>' + sampleExampleLinks(4) + "</div></div>";
    }
    return '<div class="no-results"><p>No documents from ' + esc(srcInfo ? srcInfo.name : "this source") + " yet.</p>" +
      '<div class="example-links"><span>Try a search:</span>' + sampleExampleLinks(4) + "</div></div>";
  }

  function formatResultMeta(item, isVideo) {
    var parts = [];
    if (item.author) parts.push(item.author);
    var metrics = formatMetrics(item.source, item.metrics);
    if (isVideo) {
      metrics.forEach(function (m) { parts.push(m.text); });
      if (item.publishedAt) parts.push(fmtDateSmart(item.publishedAt));
    } else {
      if (item.publishedAt) parts.push(fmtDateSmart(item.publishedAt));
      metrics.forEach(function (m) { parts.push(m.text); });
    }
    return parts.filter(Boolean).join(" · ");
  }

  function renderResult(item) {
    var src = getSource(item.source);
    var safe = safeHttpUrl(item.url);
    var titleHtml = safe
      ? '<a class="res-title" href="' + esc(safe) + '" target="_blank" rel="noopener noreferrer">' + esc(item.title) + "</a>"
      : '<span class="res-title">' + esc(item.title) + "</span>";
    var fav = sourceFavicon(item.source);
    var urlHtml = '<div class="res-url">' + fav + '<span class="url-text" title="' + esc(item.url || "") + '">' + esc(displayUrlPath(item.url)) + "</span></div>";

    // Official homepage result (navigational queries like "youtube", "github").
    if (item.official) {
      var linksHtml = (item.sitelinks || []).map(function (link) {
        var href = safeHttpUrl(link.url);
        if (!href) return "";
        return '<a class="sitelink" href="' + esc(href) + '" target="_blank" rel="noopener noreferrer">' + esc(link.title) + "</a>";
      }).join("");
      return '<article class="res res--official" data-official="' + esc(item.source) + '">' +
        titleHtml + urlHtml +
        '<p class="res-snippet">' + (item.snippetHtml || "") + "</p>" +
        (linksHtml ? '<div class="sitelinks">' + linksHtml + "</div>" : "") +
        "</article>";
    }

    var ytVideo = item.source === "youtube" && item.video && /^[A-Za-z0-9_-]{6,20}$/.test(String(item.video.videoId || ""));
    var mediaVideo = !ytVideo && item.video && safeHttpUrl(item.video.thumbnail || "");
    var isVideo = ytVideo || !!mediaVideo;
    var snippetHtml = '<p class="res-snippet">' + (item.snippetHtml || "") + "</p>";
    var metaLine = formatResultMeta(item, isVideo);
    var metaHtml = metaLine ? '<span class="res-meta-info">' + esc(metaLine) + "</span>" : "<span></span>";
    var previewLabel = ytVideo ? "Play" : (mediaVideo ? "Preview" : "Read page");
    var previewIcon = isVideo ? UI.playSmall : UI.doc;
    var externalLabel = ytVideo ? "YouTube" : "Open";
    var actions = '<span class="res-actions">' +
      '<button class="link-btn" type="button" data-preview="' + esc(item.id) + '" aria-label="' + (ytVideo ? "Play " : (mediaVideo ? "Preview video: " : "Read page: ")) + esc(item.title) + '">' + previewIcon + "<span>" + previewLabel + "</span></button>" +
      "</span>";
    var foot = '<div class="res-foot">' + metaHtml + actions + "</div>";

    if (isVideo) {
      var thumb = ytVideo
        ? "https://i.ytimg.com/vi/" + encodeURIComponent(String(item.video.videoId)) + "/hqdefault.jpg"
        : safeHttpUrl(item.video.thumbnail || "");
      var dur = item.video.duration ? '<span class="video-duration">' + esc(item.video.duration) + "</span>" : "";
      return '<article class="res res--video" data-id="' + esc(item.id) + '">' +
        titleHtml +
        '<div class="video-body">' +
        '<button class="video-thumb" type="button" data-preview="' + esc(item.id) + '" aria-label="' + (ytVideo ? "Play video: " : "Preview video: ") + esc(item.title) + '">' +
        (thumb ? '<img src="' + esc(thumb) + '" alt="" loading="lazy" width="168" height="94" referrerpolicy="no-referrer">' : "") +
        '<span class="video-play" aria-hidden="true">' + UI.playBig + "</span>" + dur + "</button>" +
        '<div class="video-info">' + urlHtml + snippetHtml + foot + "</div>" +
        "</div></article>";
    }

    return '<article class="res" data-id="' + esc(item.id) + '">' +
      titleHtml + urlHtml + snippetHtml + foot + "</article>";
  }

  function hostLabel(raw) {
    try { return new URL(raw).hostname.replace(/^www\./, ""); } catch (err) { return ""; }
  }

  function renderImageResults(items) {
    var cards = items.map(function (item) {
      var img = item.image || {};
      var safeImg = safeHttpUrl(img.url);
      var safePage = safeHttpUrl(item.url);
      if (!safeImg) return "";
      var src = getSource(item.source);
      var artist = src.name || item.sourceName || hostLabel(item.url) || "";
      var label = esc(item.title || "Image result");
      var inner = '<span class="image-thumb">' +
        '<img src="' + esc(safeImg) + '" alt="' + label + '" loading="lazy" referrerpolicy="no-referrer"></span>' +
        '<span class="image-meta"><span class="image-title">' + esc(item.title || "") + "</span>" +
        '<span class="image-source">' + esc(artist) + (safePage ? " · " + esc(hostLabel(item.url)) : "") + "</span></span>";
      if (item.id != null) {
        return '<button type="button" class="image-card" data-preview="' + esc(item.id) + '" aria-label="Open image result: ' + label + '">' + inner + "</button>";
      }
      return safePage ? '<a class="image-card" href="' + esc(safePage) + '" target="_blank" rel="noopener noreferrer">' + inner + "</a>" : "";
    }).join("");
    return '<div class="image-grid">' + (cards || '<p class="image-empty">No image results found.</p>') + "</div>";
  }

  function renderPagination(page, totalPages) {
    if (!els.pagination) return;
    if (!totalPages || totalPages <= 1) {
      els.pagination.hidden = true;
      els.pagination.innerHTML = "";
      return;
    }
    var wanted = new Set([0, totalPages - 1, page - 1, page, page + 1]);
    if (page <= 2) { wanted.add(1); wanted.add(2); wanted.add(3); }
    if (page >= totalPages - 3) { wanted.add(totalPages - 2); wanted.add(totalPages - 3); wanted.add(totalPages - 4); }
    var list = Array.from(wanted).filter(function (p) { return p >= 0 && p < totalPages; }).sort(function (a, b) { return a - b; });
    var nums = [];
    var prev = null;
    list.forEach(function (p) {
      if (prev !== null && p - prev > 1) nums.push("…");
      nums.push(p);
      prev = p;
    });
    var html = "";
    if (page > 0) {
      html += '<button type="button" class="page-link" data-page="' + (page - 1) + '" aria-label="Previous page">' + UI.chevronLeft + "<span>Previous</span></button>";
    }
    nums.forEach(function (n) {
      if (n === "…") { html += '<span class="page-ellipsis" aria-hidden="true">…</span>'; return; }
      html += '<button type="button" class="page-link' + (n === page ? " is-active" : "") + '" data-page="' + n + '"' +
        (n === page ? ' aria-current="page"' : "") + ' aria-label="Page ' + (n + 1) + '">' + (n + 1) + "</button>";
    });
    if (page < totalPages - 1) {
      html += '<button type="button" class="page-link" data-page="' + (page + 1) + '" aria-label="Next page"><span>Next</span>' + UI.chevronRight + "</button>";
    }
    els.pagination.innerHTML = html;
    els.pagination.hidden = false;
  }

  // ───────────────────────── Preview dialog ─────────────────────────

  function metaValue(v) {
    if (v == null) return "";
    if (typeof v === "boolean") return v ? "yes" : "no";
    if (Array.isArray(v)) return v.map(function (x) { return (x && typeof x === "object") ? JSON.stringify(x) : String(x); }).join(", ");
    if (typeof v === "object") return JSON.stringify(v);
    return String(v);
  }
  function prettyKey(key) {
    return String(key).replace(/([a-z0-9])([A-Z])/g, "$1 $2").replace(/[_-]+/g, " ").replace(/\b\w/g, function (c) { return c.toUpperCase(); });
  }
  function buildDocChips(doc) {
    var chips = [];
    if (doc.author) chips.push(doc.author);
    var when = doc.publishedAt || doc.updatedAt;
    if (when) chips.push(fmtDateSmart(when));
    formatMetrics(doc.source, doc.metrics).forEach(function (m) { chips.push(m.text); });
    return chips;
  }
  function youtubeVideoId(doc) {
    if (!doc || doc.source !== "youtube") return "";
    var meta = doc.meta || {};
    var vid = String(meta.videoId || doc.externalId || "");
    return /^[A-Za-z0-9_-]{6,20}$/.test(vid) ? vid : "";
  }
  function stopDialogVideo() {
    if (els.docVideo) els.docVideo.removeAttribute("src");
    if (els.docVideoWrap) els.docVideoWrap.hidden = true;
    if (els.docVideoHelp) { els.docVideoHelp.hidden = true; els.docVideoHelp.innerHTML = ""; }
    if (els.docTextLabel) els.docTextLabel.textContent = "Page content";
  }

  async function openDoc(id) {
    var seq = ++state.docSeq;
    stopDialogVideo();
    els.docLoading.hidden = false;
    els.docContent.hidden = true;
    els.docError.hidden = true;
    els.docError.textContent = "";
    els.docSource.innerHTML = "";
    if (!els.docDialog.open) {
      try { els.docDialog.showModal(); } catch (err) { els.docDialog.setAttribute("open", ""); }
    }
    els.docBody.scrollTop = 0;
    try {
      var res = await fetch("/api/doc/" + encodeURIComponent(id), { headers: { Accept: "application/json" } });
      var data = await res.json().catch(function () { return {}; });
      if (seq !== state.docSeq) return;
      if (!res.ok) throw new Error(data.error || "Could not load that page.");
      renderDoc(data, seq);
    } catch (err) {
      if (seq !== state.docSeq) return;
      els.docLoading.hidden = true;
      els.docContent.hidden = true;
      els.docError.hidden = false;
      els.docError.textContent = (err && err.message) ? err.message : "Could not load that page.";
    }
  }

  function renderDoc(data, seq) {
    if (seq !== state.docSeq) return;
    var doc = data.doc || {};
    var src = data.source || getSource(doc.source);
    els.docSource.innerHTML = sourceFavicon(doc.source) + '<span class="src-name">' + esc(src.name) + "</span>" +
      (src.category ? "<span>·</span><span>" + esc(src.category) + "</span>" : "");
    els.docTitle.textContent = doc.title || "Untitled document";

    var safe = safeHttpUrl(doc.url);
    var metaObj = doc.meta || {};
    var videoId = youtubeVideoId(doc);
    if (videoId && els.docVideo) {
      var embedBase = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(videoId);
      els.docVideoWrap.hidden = false;
      els.docVideo.src = embedBase + "?rel=0&modestbranding=1&playsinline=1";
      els.docVideo.title = (doc.title || "YouTube video") + " — video player";
      els.docTextLabel.textContent = "Video description";
      if (els.docVideoHelp) {
        els.docVideoHelp.hidden = false;
        els.docVideoHelp.innerHTML = 'Player not starting? <a href="' + esc(safe || ("https://www.youtube.com/watch?v=" + encodeURIComponent(videoId))) + '" target="_blank" rel="noopener noreferrer">Watch on YouTube</a>';
      }
    } else {
      stopDialogVideo();
    }
    var docImageUrl = safeHttpUrl(metaObj.thumbnail || metaObj.image || "");
    if (!videoId && docImageUrl && els.docImage && els.docImageWrap) {
      els.docImageWrap.hidden = false;
      els.docImage.src = docImageUrl;
      els.docImage.alt = doc.title || "";
    } else if (els.docImage && els.docImageWrap) {
      els.docImage.removeAttribute("src");
      els.docImageWrap.hidden = true;
    }

    if (safe) {
      els.docUrl.href = safe;
      els.docUrl.textContent = safe;
      els.docUrl.hidden = false;
    } else {
      els.docUrl.removeAttribute("href");
      els.docUrl.hidden = true;
    }

    var chips = buildDocChips(doc);
    els.docChips.innerHTML = chips.map(function (c) { return "<span>" + esc(c) + "</span>"; }).join("");
    els.docChips.hidden = !chips.length;

    var summary = doc.summary || "";
    els.docSummary.textContent = summary;
    els.docSummary.hidden = !summary || !!videoId;

    var actions = "";
    if (safe) actions += '<a class="btn-primary" href="' + esc(safe) + '" target="_blank" rel="noopener noreferrer">' + (videoId ? "Watch on YouTube" : "Open original page") + ' <span aria-hidden="true">↗</span></a>';
    els.docActions.innerHTML = actions;

    if (els.docCommentsWrap && els.docComments) {
      var comments = videoId && Array.isArray(metaObj.comments) ? metaObj.comments.filter(function (c) { return c && c.text; }) : [];
      if (comments.length) {
        els.docCommentsWrap.hidden = false;
        els.docComments.innerHTML = comments.map(function (c) {
          return '<div class="doc-comment"><div class="doc-comment-head"><strong>' + esc(c.author || "Viewer") + "</strong>" +
            (c.published ? "<span>" + esc(c.published) + "</span>" : "") + "</div>" +
            '<p class="doc-comment-text">' + esc(c.text || "") + "</p></div>";
        }).join("");
      } else {
        els.docCommentsWrap.hidden = true;
        els.docComments.innerHTML = "";
      }
    }

    var tags = doc.tags || [];
    els.docTags.innerHTML = tags.map(function (t) {
      return '<button type="button" class="tag-chip" data-doc-tag="' + esc(t) + '">' + esc(t) + "</button>";
    }).join("");
    els.docTags.hidden = !tags.length;

    els.docText.textContent = doc.text || doc.summary || "No full text is available for this page.";
    els.docText.scrollTop = 0;

    var pairs = [];
    if (doc.externalId) pairs.push(["External ID", doc.externalId]);
    if (doc.crawledAt) pairs.push(["Crawled", fmtFullDate(doc.crawledAt)]);
    if (doc.publishedAt) pairs.push(["Published", fmtFullDate(doc.publishedAt)]);
    if (doc.updatedAt) pairs.push(["Updated", fmtFullDate(doc.updatedAt)]);
    var meta = doc.meta || {};
    var hiddenMeta = { searchQuery: true, sourceFeed: true, pageFetched: true, pageWordCount: true, query: true, comments: true, commentsFetched: true };
    Object.keys(meta).forEach(function (key) {
      if (hiddenMeta[key]) return;
      var val = metaValue(meta[key]);
      if (!val) return;
      if (val.length > 500) val = val.slice(0, 497) + "…";
      pairs.push([prettyKey(key), val]);
    });
    if (!pairs.length) {
      els.docMetaWrap.hidden = true;
      els.docMeta.innerHTML = "";
    } else {
      els.docMetaWrap.hidden = false;
      els.docMetaWrap.open = false;
      els.docMeta.innerHTML = "";
      pairs.forEach(function (pair) {
        var dt = document.createElement("dt");
        dt.textContent = pair[0];
        var dd = document.createElement("dd");
        dd.textContent = pair[1];
        els.docMeta.appendChild(dt);
        els.docMeta.appendChild(dd);
      });
    }

    els.docLoading.hidden = true;
    els.docError.hidden = true;
    els.docContent.hidden = false;
  }

  // ───────────────────────── Theme ─────────────────────────

  function updateThemeUi() {
    var dark = document.documentElement.dataset.theme === "dark";
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", dark ? "#202124" : "#ffffff");
    if (els.themeToggle) {
      var label = dark ? "Switch to light theme" : "Switch to dark theme";
      els.themeToggle.setAttribute("aria-label", label);
      els.themeToggle.setAttribute("title", label);
    }
  }
  function toggleTheme() {
    var next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("lemph-theme", next); } catch (err) { /* ignore */ }
    updateThemeUi();
  }

  // ───────────────────────── Routing ─────────────────────────

  function handleRoute(opts) {
    opts = opts || {};
    var path = location.pathname.replace(/\/+$/, "") || "/";
    var params = new URLSearchParams(location.search);

    if (path === "/browser") {
      cancelSearch();
      setView("browser");
      if (opts.scroll) window.scrollTo(0, 0);
      return;
    }

    if (path === "/" || path === "/search") {
      var hashParams = new URLSearchParams(String(location.hash || "").replace(/^#/, ""));
      var hashQ = (hashParams.get("q") || "").trim().slice(0, 200);
      var hashPrivate = hashParams.get("private") === "1" || !!hashQ;
      var keepPrivate = state.encryptedPrivate;
      var useHash = hashQ || hashPrivate;
      var routeParams = useHash ? hashParams : params;
      var encryptedPrivate = hashPrivate || (!hashQ && keepPrivate && path === "/");
      var q = (routeParams.get("q") || "").trim().slice(0, 200);
      var tab = (routeParams.get("tab") || "all").toLowerCase();
      if (TABS.indexOf(tab) === -1) tab = "all";
      var source = routeParams.get("source") || null;
      if (source && state.sourceMap.size && !state.sourceMap.has(source)) source = null;
      if (source && !/^[a-z0-9_-]+$/.test(source)) source = null;
      var sort = routeParams.get("sort") === "recent" ? "recent" : "relevance";
      var page = parseInt(routeParams.get("page") || "0", 10);
      if (!isFinite(page) || page < 0) page = 0;
      if (!q) { tab = "all"; sort = "relevance"; page = 0; }
      state.q = q;
      state.tab = tab;
      state.source = source;
      state.sort = sort;
      state.page = page;
      state.encryptedPrivate = encryptedPrivate && !!q || (encryptedPrivate && path === "/");
      syncInputs(q);

      if (useHash) {
        try { history.replaceState({}, "", path === "/" && !q ? "/" : "/search"); } catch (err) {}
      } else if (path === "/" && (q || source)) {
        history.replaceState({}, "", urlForState(q, tab, source, sort, page));
      }

      if (q || source) {
        setView("results");
        executeSearch();
      } else {
        cancelSearch();
        setView("home");
        renderHome();
      }
      if (opts.scroll) window.scrollTo(0, 0);
      return;
    }

    cancelSearch();
    setView("home");
    renderHome();
  }

  // ───────────────────────── Events ─────────────────────────

  function visibleSearchInput() {
    return state.view === "home" ? els.heroSearchInput : els.headerSearchInput;
  }

  function bindEvents() {
    var closeHero = setupSuggest(els.heroSearchForm, els.heroSearchInput, els.heroSuggest, els.heroClear);
    var closeHeader = setupSuggest(els.headerSearchForm, els.headerSearchInput, els.headerSuggest, els.headerClear);
    function closeAllSuggest() { closeHero(); closeHeader(); }

    on(els.heroSearchForm, "submit", function (e) {
      e.preventDefault();
      closeAllSuggest();
      submitSearch(els.heroSearchInput.value);
    });
    on(els.headerSearchForm, "submit", function (e) {
      e.preventDefault();
      closeAllSuggest();
      submitSearch(els.headerSearchInput.value);
    });
    on(els.homeSearchBtn, "click", function () {
      closeAllSuggest();
      submitSearch(els.heroSearchInput.value);
    });
    on(els.feelingCuriousBtn, "click", function () {
      var terms = exampleTerms(8);
      var pick = terms[Math.floor(Math.random() * terms.length)] || "python tutorial";
      submitSearch(pick);
    });

    on(els.themeToggle, "click", toggleTheme);
    on(els.footerThemeBtn, "click", toggleTheme);

    on(els.copySearchUrlBtn, "click", function () {
      var text = els.searchUrlTemplate ? els.searchUrlTemplate.textContent.trim() : "";
      var note = els.copySearchUrlNote;
      function done(ok) {
        if (els.copySearchUrlBtn) els.copySearchUrlBtn.textContent = ok ? "Copied" : "Select + copy";
        if (note) note.textContent = ok ? "Search URL copied to clipboard." : "Select the URL above and copy it manually.";
        if (!ok && els.searchUrlTemplate) {
          try {
            var range = document.createRange();
            range.selectNodeContents(els.searchUrlTemplate);
            var sel = window.getSelection();
            sel.removeAllRanges();
            sel.addRange(range);
          } catch (err) { /* ignore */ }
        }
        setTimeout(function () {
          if (els.copySearchUrlBtn) els.copySearchUrlBtn.textContent = "Copy";
          if (note) note.textContent = "";
        }, 2200);
      }
      function fallbackCopy() {
        if (!els.searchUrlTemplate) { done(false); return; }
        try {
          var range = document.createRange();
          range.selectNodeContents(els.searchUrlTemplate);
          var sel = window.getSelection();
          sel.removeAllRanges();
          sel.addRange(range);
          var copied = false;
          try { copied = document.execCommand("copy"); } catch (err) { copied = false; }
          done(copied);
        } catch (err) {
          done(false);
        }
      }
      if (!text) { done(false); return; }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done(true); }, fallbackCopy);
      } else {
        fallbackCopy();
      }
    });

    on(document, "click", function (e) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      var link = e.target.closest("a[data-link], a[data-source-link]");
      if (!link) return;
      e.preventDefault();
      if (link.dataset.sourceLink) submitBrowse(link.dataset.sourceLink);
      else if (link.dataset.link === "browser") navigate("/browser");
      else navigate("/");
    });

    on(window, "popstate", function () { handleRoute({ scroll: false }); });

    on(els.exampleRow, "click", function (e) {
      var chip = e.target.closest("[data-example]");
      if (chip) submitSearch(chip.dataset.example);
    });

    on(els.sortSelect, "change", function () { setSort(els.sortSelect.value); });

    on(els.resultsList, "error", function (e) {
      var img = e.target;
      if (!img || img.tagName !== "IMG") return;
      var thumb = img.closest(".video-thumb");
      if (thumb) thumb.classList.add("is-broken");
      var imageCard = img.closest(".image-card");
      if (imageCard) imageCard.classList.add("is-broken");
    }, true);

    on(els.resultsView, "click", function (e) {
      var preview = e.target.closest("[data-preview]");
      if (preview) { openDoc(Number(preview.dataset.preview)); return; }
      var searchLink = e.target.closest("[data-search]");
      if (searchLink) { submitSearch(searchLink.dataset.search); return; }
      var tabBtn = e.target.closest("[data-tab]");
      if (tabBtn) { setTab(tabBtn.dataset.tab); return; }
      var clear = e.target.closest("[data-clear-source]");
      if (clear) { setSourceFilter(null); return; }
      var sourceBtn = e.target.closest("[data-source]");
      if (sourceBtn) { setSourceFilter(sourceBtn.dataset.source || null); return; }
      var pageBtn = e.target.closest("[data-page]");
      if (pageBtn) { if (!pageBtn.disabled) goToPage(Number(pageBtn.dataset.page)); return; }
      var tag = e.target.closest("[data-tag-search]");
      if (tag) { submitSearch(tag.dataset.tagSearch); return; }
      var ex = e.target.closest("[data-example]");
      if (ex) { submitSearch(ex.dataset.example); return; }
      var reset = e.target.closest("[data-reset-filters]");
      if (reset) { submitSearch(state.q); return; }
      var retry = e.target.closest("#retrySearchBtn");
      if (retry) { executeSearch(); return; }
    });

    on(els.docClose, "click", function () { els.docDialog.close(); });
    on(els.docDialog, "click", function (e) { if (e.target === els.docDialog) els.docDialog.close(); });
    on(els.docDialog, "close", function () { state.docSeq += 1; stopDialogVideo(); });
    on(els.docContent, "click", function (e) {
      var tag = e.target.closest("[data-doc-tag]");
      if (tag) {
        var term = tag.dataset.docTag;
        els.docDialog.close();
        submitSearch(term);
        return;
      }
      var srcBtn = e.target.closest("[data-doc-source]");
      if (srcBtn) {
        var slug = srcBtn.dataset.docSource;
        els.docDialog.close();
        submitBrowse(slug);
      }
    });

    on(document, "keydown", function (e) {
      if (els.docDialog && els.docDialog.open) return;
      var target = e.target;
      var typing = target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable);
      if (e.key === "/" && !typing && !e.metaKey && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        var input = visibleSearchInput();
        if (input) { input.focus(); input.select(); }
      } else if ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        var input2 = visibleSearchInput();
        if (input2) { input2.focus(); input2.select(); }
      }
    });
  }

  async function init() {
    cacheEls();
    updateThemeUi();
    bindEvents();
    await loadStats();
    handleRoute({ scroll: false });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
