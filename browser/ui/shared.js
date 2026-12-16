/* Lemph Browser shared helpers. */
(function () {
  "use strict";

  function resolveTheme(theme) {
    if (theme === "dark" || theme === "light") return theme;
    try {
      return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    } catch (err) {
      return "light";
    }
  }

  window.lemphSetTheme = function (theme) {
    document.documentElement.dataset.theme = resolveTheme(theme);
  };

  window.lemphResolveTheme = resolveTheme;

  window.lemphEsc = function (value) {
    var map = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) { return map[c]; });
  };

  window.lemphIpc = function (payload) {
    try {
      if (window.ipc && window.ipc.postMessage) window.ipc.postMessage(JSON.stringify(payload));
    } catch (err) {
      /* ignore */
    }
  };

  window.lemphIcons = {
    lemph: '<svg viewBox="0 0 32 32" fill="none" aria-hidden="true"><circle cx="13.5" cy="13.5" r="8.6" stroke="currentColor" stroke-width="3.2"/><path d="M10.9 9.4v8.4h5" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="m20 20 7.2 7.2" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/></svg>',
    globe: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="8" cy="8" r="5.7"/><path d="M2.5 8h11M8 2.3c1.6 1.6 2.4 3.5 2.4 5.7S9.6 12.1 8 13.7M8 2.3C6.4 3.9 5.6 5.8 5.6 8s.8 4.1 2.4 5.7"/></svg>',
    settings: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" aria-hidden="true"><path d="M3 5.5h8.5M15.8 5.5H17M3 10h2.3M9.3 10H17M3 14.5h6.3M13.6 14.5H17"/><circle cx="13.7" cy="5.5" r="1.8"/><circle cx="7.2" cy="10" r="1.8"/><circle cx="11.5" cy="14.5" r="1.8"/></svg>',
    clock: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="8" cy="8" r="5.8"/><path d="M8 4.6V8l2.3 1.5"/></svg>',
    settingsTab: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" aria-hidden="true"><path d="M3 5.5h8.5M15.8 5.5H17M3 10h2.3M9.3 10H17M3 14.5h6.3M13.6 14.5H17"/><circle cx="13.7" cy="5.5" r="1.8"/><circle cx="7.2" cy="10" r="1.8"/><circle cx="11.5" cy="14.5" r="1.8"/></svg>',
    close: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="m4.5 4.5 7 7M11.5 4.5l-7 7"/></svg>',
    plus: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M8 3v10M3 8h10"/></svg>',
    star: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="m10 2.6 2.25 4.56 5.03.73-3.64 3.55.86 5.01L10 14.08 5.5 16.45l.86-5.01L2.72 7.89l5.03-.73L10 2.6Z"/></svg>',
    starFilled: '<svg viewBox="0 0 20 20" fill="currentColor" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="m10 2.6 2.25 4.56 5.03.73-3.64 3.55.86 5.01L10 14.08 5.5 16.45l.86-5.01L2.72 7.89l5.03-.73L10 2.6Z"/></svg>',
    download: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 3v9.5"/><path d="m6.2 9.4 3.8 3.8 3.8-3.8"/><path d="M3.5 15.8h13"/></svg>',
    downloadTab: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 3v9.5"/><path d="m6.2 9.4 3.8 3.8 3.8-3.8"/><path d="M3.5 15.8h13"/></svg>',
    puzzle: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.6 3.2a1.7 1.7 0 0 1 3.4 0c0 .5-.2.8-.2 1.2h2.7a1 1 0 0 1 1 1v2.4c.4 0 .7-.2 1.2-.2a1.7 1.7 0 0 1 0 3.4c-.5 0-.8-.2-1.2-.2v2.5a1 1 0 0 1-1 1h-2.4c0 .4.2.7.2 1.2a1.7 1.7 0 0 1-3.4 0c0-.5.2-.8.2-1.2H4.7a1 1 0 0 1-1-1v-2.4c.4 0 .7.2 1.2.2a1.7 1.7 0 0 1 0-3.4c.5 0 .8.2 1.2.2V5.4a1 1 0 0 1 1-1h.7c0-.4-.2-.7-.2-1.2Z"/></svg>',
    copy: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="7" y="7" width="9" height="9" rx="1.5"/><path d="M13 7V5.5A1.5 1.5 0 0 0 11.5 4h-6A1.5 1.5 0 0 0 4 5.5v6A1.5 1.5 0 0 0 5.5 13H7"/></svg>',
    folder: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6.2A1.7 1.7 0 0 1 4.7 4.5h3.1l1.5 1.8h6A1.7 1.7 0 0 1 17 8v5.8a1.7 1.7 0 0 1-1.7 1.7H4.7A1.7 1.7 0 0 1 3 13.8V6.2Z"/></svg>',
    file: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 2.8h6.2L15 6.6v10.6H5V2.8Z"/><path d="M11.2 2.8v3.8H15"/><path d="M7.4 10.2h5.2M7.4 12.8h3.6"/></svg>',
    key: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="7" cy="10" r="3.2"/><path d="M10.2 10H17M14.2 10v2.3M16.6 10v1.8"/></svg>'
  };
})();
