(function () {
  if (window.__lemphBrowserInit) return;
  window.__lemphBrowserInit = true;
  function send(obj) {
    try {
      if (window.ipc && window.ipc.postMessage) window.ipc.postMessage(JSON.stringify(obj));
    } catch (err) { /* ignore */ }
  }
  function reportUrl() {
    try { send({ cmd: "content_url", url: String(location.href) }); } catch (err) {}
  }
  function reportFavicon() {
    try {
      var link = document.querySelector('link[rel~="icon"]') || document.querySelector('link[rel="shortcut icon"]');
      if (link && link.href) send({ cmd: "favicon", href: String(link.href) });
    } catch (err) {}
  }

  // Built-in ad and tracker blocking. The blocklists ship with the browser;
  // nothing is sent to a remote service.
  var privacy = window.__lemphPrivacy || { adBlocking: false, trackerBlocking: false, httpsOnly: false };
  var AD_HOSTS = [
    "doubleclick.net", "googlesyndication.com", "googleadservices.com", "adservice.google.com",
    "amazon-adsystem.com", "adnxs.com", "rubiconproject.com", "pubmatic.com", "openx.net",
    "casalemedia.com", "3lift.com", "smartadserver.com", "sharethrough.com", "teads.tv",
    "spotxchange.com", "spotx.tv", "connatix.com", "vidazoo.com", "exoclick.com",
    "juicyads.com", "popads.net", "propellerads.com", "adroll.com", "criteo.com", "criteo.net",
    "taboola.com", "outbrain.com", "revcontent.com", "mgid.com", "zergnet.com", "yieldmo.com",
    "moatads.com", "adsrvr.org", "springserve.com", "tremorhub.com", "districtm.io",
    "loopme.me", "appnexus.com", "adform.net", "360yield.com", "gumgum.com", "media.net",
    "yieldlab.net", "improvedigital.com", "spotx.com", "bidswitch.net", "tremorvideo.com"
  ];
  var TRACKER_HOSTS = [
    "google-analytics.com", "googletagmanager.com", "googletagservices.com", "analytics.google.com",
    "facebook.net", "connect.facebook.net", "pixel.facebook.com", "scorecardresearch.com",
    "quantserve.com", "quantcount.com", "hotjar.com", "mixpanel.com", "segment.io", "segment.com",
    "amplitude.com", "fullstory.com", "clarity.ms", "mouseflow.com", "luckyorange.com",
    "heap.io", "heapanalytics.com", "newrelic.com", "nr-data.net", "branch.io", "adjust.com",
    "appsflyer.com", "kochava.com", "chartbeat.com", "parsely.com", "hubspot.com",
    "hs-analytics.net", "hs-scripts.com", "marketo.com", "munchkin.marketo.net", "pardot.com",
    "omtrdc.net", "demdex.net", "everesttech.net", "mc.yandex.ru", "statcounter.com",
    "analytics.twitter.com", "ads-twitter.com", "ct.pinterest.com", "sc-static.net",
    "snapchat.com/p", "tr.snapchat.com", "bugfender.com", "logrocket.com", "smartlook.com"
  ];
  var AD_SELECTORS = [
    ".adsbygoogle", "ins.adsbygoogle", "[id^=\"google_ads_iframe\"]", "[id^=\"div-gpt-ad\"]",
    "iframe[src*=\"doubleclick.net\"]", "iframe[src*=\"googlesyndication.com\"]",
    "iframe[src*=\"amazon-adsystem.com\"]", "[data-ad-slot]", "[data-ad-client]",
    "#taboola-below-article-thumbnails", ".trc_rbox_container", "[id^=\"taboola-\"]",
    ".OUTBRAIN", "[id^=\"outbrain_widget\"]", ".ad-slot", ".ad-banner", ".ad-container",
    ".ads-container", ".sponsored-ad", "[aria-label=\"Advertisement\"]"
  ];
  var blockedCount = 0;
  var reportTimer = null;
  function reportBlocked() {
    if (reportTimer) return;
    reportTimer = window.setTimeout(function () {
      reportTimer = null;
      send({ cmd: "privacy_blocked", count: blockedCount });
    }, 250);
  }
  function noteBlocked() {
    blockedCount += 1;
    reportBlocked();
  }
  function isLocalHost(host) {
    return host === "localhost" || host === "127.0.0.1" || host === "::1" || host === "[::1]";
  }
  function hostInList(host, list) {
    for (var i = 0; i < list.length; i++) {
      var domain = list[i];
      if (host === domain || (host.length > domain.length && host.slice(-(domain.length + 1)) === "." + domain)) return true;
    }
    return false;
  }
  function shouldBlock(rawUrl) {
    if (!privacy.adBlocking && !privacy.trackerBlocking) return false;
    try {
      var url = new URL(String(rawUrl), location.href);
      if (url.protocol !== "http:" && url.protocol !== "https:") return false;
      var host = url.hostname.toLowerCase();
      if (isLocalHost(host)) return false;
      if (privacy.trackerBlocking && hostInList(host, TRACKER_HOSTS)) return true;
      if (privacy.adBlocking && hostInList(host, AD_HOSTS)) return true;
    } catch (err) {}
    return false;
  }
  function installPrivacy() {
    if (location.protocol !== "http:" && location.protocol !== "https:") return;
    if (privacy.adBlocking) {
      try {
        var style = document.createElement("style");
        style.setAttribute("data-lemph-privacy", "ads");
        style.textContent = AD_SELECTORS.join(",\n") + " { display: none !important; visibility: hidden !important; }";
        (document.head || document.documentElement).appendChild(style);
      } catch (err) {}
    }
    if (privacy.adBlocking || privacy.trackerBlocking) {
      try {
        var originalFetch = window.fetch;
        if (originalFetch) {
          window.fetch = function (input, init) {
            var raw = typeof input === "string" ? input : (input && input.url) || String(input);
            if (shouldBlock(raw)) {
              noteBlocked();
              return Promise.reject(new TypeError("Blocked by Lemph Browser"));
            }
            return originalFetch.apply(this, arguments);
          };
        }
        if (window.XMLHttpRequest && XMLHttpRequest.prototype) {
          var originalOpen = XMLHttpRequest.prototype.open;
          var originalSend = XMLHttpRequest.prototype.send;
          XMLHttpRequest.prototype.open = function (method, url) {
            try { this.__lemphBlocked = shouldBlock(url); } catch (err) { this.__lemphBlocked = false; }
            if (this.__lemphBlocked) noteBlocked();
            return originalOpen.apply(this, arguments);
          };
          XMLHttpRequest.prototype.send = function () {
            if (this.__lemphBlocked) {
              try {
                if (typeof this.onerror === "function") this.onerror(new Event("error"));
                this.dispatchEvent(new Event("error"));
              } catch (err) {}
              return;
            }
            return originalSend.apply(this, arguments);
          };
        }
        if (navigator.sendBeacon) {
          var originalBeacon = navigator.sendBeacon.bind(navigator);
          navigator.sendBeacon = function (url, data) {
            if (shouldBlock(url)) { noteBlocked(); return false; }
            return originalBeacon(url, data);
          };
        }
      } catch (err) {}
      // Also hide dynamically inserted ad iframes that match a blocked host.
      try {
        var observer = new MutationObserver(function (mutations) {
          mutations.forEach(function (mutation) {
            for (var i = 0; i < mutation.addedNodes.length; i++) {
              var node = mutation.addedNodes[i];
              if (!node || node.nodeType !== 1) continue;
              if (node.tagName === "IFRAME" && shouldBlock(node.src || node.getAttribute("data-src") || "")) {
                node.style.display = "none";
              }
              if (node.querySelectorAll) {
                node.querySelectorAll("iframe").forEach(function (frame) {
                  if (shouldBlock(frame.src || "")) frame.style.display = "none";
                });
              }
            }
          });
        });
        observer.observe(document.documentElement || document, { childList: true, subtree: true });
      } catch (err) {}
    }
    if (privacy.httpsOnly) {
      try {
        if (location.protocol === "http:" && !isLocalHost(location.hostname)) {
          location.replace(location.href.replace(/^http:/i, "https:"));
          return;
        }
      } catch (err) {}
      document.addEventListener("click", function (event) {
        try {
          var anchor = event.target && event.target.closest ? event.target.closest("a[href]") : null;
          if (!anchor) return;
          var url = new URL(anchor.href, location.href);
          if (url.protocol === "http:" && !isLocalHost(url.hostname)) {
            url.protocol = "https:";
            anchor.href = url.href;
          }
        } catch (err) {}
      }, true);
    }
    send({ cmd: "privacy_blocked", count: blockedCount });
  }
  try { installPrivacy(); } catch (err) {}

  try {
    var originalPush = history.pushState;
    history.pushState = function () {
      var result = originalPush.apply(this, arguments);
      reportUrl();
      return result;
    };
    var originalReplace = history.replaceState;
    history.replaceState = function () {
      var result = originalReplace.apply(this, arguments);
      reportUrl();
      return result;
    };
  } catch (err) {}
  window.addEventListener("popstate", reportUrl);
  window.addEventListener("hashchange", reportUrl);
  document.addEventListener("DOMContentLoaded", reportFavicon);
  window.addEventListener("load", function () {
    reportUrl();
    reportFavicon();
  });
  // Login form autofill button. Credentials are only requested when clicked.
  function setupPasswordAutofill() {
    if (location.protocol !== "http:" && location.protocol !== "https:") return;
    function hasPasswordField() {
      var fields = document.querySelectorAll('input[type="password"]');
      for (var i = 0; i < fields.length; i++) {
        var rect = fields[i].getBoundingClientRect();
        if (fields[i].offsetParent !== null || rect.width > 0 || rect.height > 0) return true;
      }
      return fields.length > 0;
    }
    function setNativeValue(input, value) {
      try {
        var setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
        setter.call(input, value);
      } catch (err) { input.value = value; }
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }
    function findUsernameField(passField) {
      var form = passField.form || document;
      var candidates = form.querySelectorAll('input[type="email"], input[autocomplete="username"], input[autocomplete="email"], input[type="text"], input[type="tel"]');
      var best = null;
      for (var i = 0; i < candidates.length; i++) {
        var input = candidates[i];
        if (input === passField || input.type === "password" || input.disabled) continue;
        var pos = passField.compareDocumentPosition(input);
        if (pos & Node.DOCUMENT_POSITION_PRECEDING) best = input;
      }
      if (best) return best;
      for (var j = 0; j < candidates.length; j++) {
        if (candidates[j].type === "email" || candidates[j].autocomplete === "username") return candidates[j];
      }
      return candidates.length ? candidates[0] : null;
    }
    function addButton() {
      if (document.getElementById("lemph-autofill-btn") || !hasPasswordField()) return;
      try {
        var style = document.createElement("style");
        style.setAttribute("data-lemph-autofill", "1");
        style.textContent = "#lemph-autofill-btn{position:fixed;right:16px;bottom:62px;z-index:2147483644;padding:8px 12px;border:1px solid #1a73e8;border-radius:999px;background:#ffffff;color:#1a73e8;font:600 12px/1.2 Arial,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;box-shadow:0 2px 10px rgba(32,33,36,.22);cursor:pointer}#lemph-autofill-btn:hover{background:#e8f0fe}@media (prefers-color-scheme:dark){#lemph-autofill-btn{background:#292a2d;color:#8ab4f8;border-color:#8ab4f8}#lemph-autofill-btn:hover{background:#394457}}";
        (document.head || document.documentElement).appendChild(style);
      } catch (err) {}
      var button = document.createElement("button");
      button.id = "lemph-autofill-btn";
      button.type = "button";
      button.textContent = "Autofill password";
      button.title = "Fill a saved login from Lemph Browser";
      button.addEventListener("click", function (event) {
        event.preventDefault();
        button.textContent = "Checking saved logins…";
        send({ cmd: "password_autofill_request" });
      });
      document.body.appendChild(button);
    }
    window.lemphFillPassword = function (username, password) {
      var fields = document.querySelectorAll('input[type="password"]');
      var passField = null;
      for (var i = 0; i < fields.length; i++) {
        if (!passField || fields[i].offsetParent !== null) { passField = fields[i]; if (fields[i].offsetParent !== null) break; }
      }
      var button = document.getElementById("lemph-autofill-btn");
      if (!passField) {
        if (button) button.textContent = "No login form found";
        return;
      }
      if (username) {
        var userField = findUsernameField(passField);
        if (userField) setNativeValue(userField, username);
      }
      setNativeValue(passField, password);
      try { passField.focus(); } catch (err) {}
      if (button) {
        button.textContent = "Password filled";
        window.setTimeout(function () { button.textContent = "Autofill password"; }, 1800);
      }
    };
    window.lemphAutofillStatus = function (ok) {
      var button = document.getElementById("lemph-autofill-btn");
      if (!button) return;
      button.textContent = ok === null ? "Autofill cancelled" : ok ? "Password filled" : "No saved login for this site";
      window.setTimeout(function () { button.textContent = "Autofill password"; }, 2000);
    };
    addButton();
    try {
      new MutationObserver(addButton).observe(document.documentElement || document, { childList: true, subtree: true });
    } catch (err) {}
  }
  try { setupPasswordAutofill(); } catch (err) {}

  window.addEventListener("keydown", function (event) {
    var mod = event.ctrlKey || event.metaKey;
    var key = String(event.key || "").toLowerCase();
    if (mod && !event.altKey) {
      if (key === "t") { event.preventDefault(); send({ cmd: "shortcut", name: "new_tab" }); }
      else if (key === "w") { event.preventDefault(); send({ cmd: "shortcut", name: "close_tab" }); }
      else if (key === "l") { event.preventDefault(); send({ cmd: "shortcut", name: "focus_omnibox" }); }
      else if (key === "r") { event.preventDefault(); send({ cmd: "shortcut", name: "reload" }); }
      else if (key === "tab") { event.preventDefault(); send({ cmd: "shortcut", name: event.shiftKey ? "prev_tab" : "next_tab" }); }
      return;
    }
    if (event.altKey && !mod && !event.shiftKey) {
      if (event.key === "ArrowLeft") { event.preventDefault(); send({ cmd: "shortcut", name: "back" }); }
      else if (event.key === "ArrowRight") { event.preventDefault(); send({ cmd: "shortcut", name: "forward" }); }
    }
  }, true);
})();
