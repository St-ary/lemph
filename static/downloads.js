/* Lemph Browser downloads — live aggregate analytics. */
(function () {
  "use strict";

  var nf = new Intl.NumberFormat("en-US");
  var PLATFORMS = ["windows", "linux", "android"];

  function formatCount(value) {
    return nf.format(Math.max(0, Number(value) || 0));
  }

  function formatBytes(bytes) {
    var value = Number(bytes);
    if (!isFinite(value) || value <= 0) return "";
    if (value < 1024) return value + " B";
    var units = ["KB", "MB", "GB"];
    var index = -1;
    do {
      value /= 1024;
      index += 1;
    } while (value >= 1024 && index < units.length - 1);
    return value.toFixed(value >= 10 ? 1 : 2) + " " + units[index];
  }

  function timeAgo(iso) {
    if (!iso) return "";
    var then = new Date(iso);
    if (isNaN(then.getTime())) return "";
    var seconds = Math.max(0, (Date.now() - then.getTime()) / 1000);
    if (seconds < 10) return "just now";
    if (seconds < 60) return Math.floor(seconds) + "s ago";
    var minutes = seconds / 60;
    if (minutes < 60) return Math.floor(minutes) + "m ago";
    var hours = minutes / 60;
    if (hours < 24) return Math.floor(hours) + "h ago";
    return Math.floor(hours / 24) + "d ago";
  }

  function $(sel, root) {
    return (root || document).querySelector(sel);
  }

  function setText(sel, value) {
    var el = $(sel);
    if (el) el.textContent = value;
  }

  function updateArtifacts(artifacts) {
    if (!artifacts) return;
    PLATFORMS.forEach(function (name) {
      var info = artifacts[name];
      if (!info) return;
      var sizeEl = $('[data-size="' + name + '"]');
      if (sizeEl && info.bytes) sizeEl.textContent = "~" + formatBytes(info.bytes);
      var setupSizeEl = $('[data-size="' + name + '-setup"]');
      if (setupSizeEl && info.setup_bytes) setupSizeEl.textContent = "~" + formatBytes(info.setup_bytes);
      var btn = $('[data-download="' + name + '"]');
      if (btn) {
        if (info.available === false) {
          btn.classList.add("is-unavailable");
          btn.setAttribute("aria-disabled", "true");
        } else {
          btn.classList.remove("is-unavailable");
          btn.removeAttribute("aria-disabled");
        }
      }
      var setupBtn = $('[data-setup="' + name + '"]');
      if (setupBtn) {
        if (info.setup_available === false) {
          setupBtn.classList.add("is-unavailable");
          setupBtn.setAttribute("aria-disabled", "true");
        } else {
          setupBtn.classList.remove("is-unavailable");
          setupBtn.removeAttribute("aria-disabled");
        }
      }
    });
  }

  function renderChart(daily) {
    var chart = $("#downloadChart");
    if (!chart) return;
    var rows = Array.isArray(daily) ? daily : [];
    var max = 0;
    rows.forEach(function (row) { max = Math.max(max, Number(row.total) || 0); });
    chart.innerHTML = "";
    rows.forEach(function (row) {
      var total = Number(row.total) || 0;
      var col = document.createElement("div");
      col.className = "chart-col";

      var value = document.createElement("span");
      value.className = "chart-value";
      value.textContent = total ? formatCount(total) : "";

      var track = document.createElement("span");
      track.className = "chart-track";
      var bar = document.createElement("span");
      bar.className = "chart-bar" + (total ? "" : " is-zero");
      var height = total && max ? Math.max(8, Math.round((total / max) * 100)) : 2;
      bar.style.height = height + "%";
      bar.title = row.date + ": " + formatCount(total) + " download" + (total === 1 ? "" : "s");
      track.appendChild(bar);

      var label = document.createElement("span");
      label.className = "chart-label";
      var parts = String(row.date || "").split("-");
      if (parts.length === 3) {
        var dt = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
        label.textContent = dt.toLocaleDateString("en-US", { month: "short", day: "numeric" });
      } else {
        label.textContent = row.date || "";
      }

      col.appendChild(value);
      col.appendChild(track);
      col.appendChild(label);
      chart.appendChild(col);
    });
  }

  function render(data) {
    data = data || {};
    var platforms = data.platforms || {};
    var total = Number(data.total) || 0;
    setText('[data-stat="total"]', formatCount(total));
    PLATFORMS.forEach(function (name) {
      var count = Number(platforms[name]) || 0;
      var share = total ? Math.round((count / total) * 100) : 0;
      setText('[data-stat="' + name + '"]', formatCount(count));
      setText('[data-share="' + name + '"]', share + "%");
      var bar = $('[data-bar="' + name + '"]');
      if (bar) bar.style.width = share + "%";
    });
    var last = $("#lastDownload");
    if (last) {
      if (data.lastDownloadAt) {
        last.textContent = "Last download " + timeAgo(data.lastDownloadAt);
        last.setAttribute("title", data.lastDownloadAt);
      } else {
        last.textContent = "No downloads yet";
        last.removeAttribute("title");
      }
    }
    updateArtifacts(data.artifacts);
    renderChart(data.daily);
    var status = $("#analyticsStatus");
    if (status) {
      var stamp = new Date();
      status.textContent = "Live · updated " + stamp.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", second: "2-digit" }) + " · anonymous aggregate counts only";
    }
  }

  var failed = false;
  function refresh() {
    fetch("/api/downloads/stats", { cache: "no-store", headers: { Accept: "application/json" } })
      .then(function (res) {
        if (!res.ok) throw new Error("stats request failed");
        return res.json();
      })
      .then(function (data) {
        failed = false;
        render(data);
      })
      .catch(function () {
        failed = true;
        var status = $("#analyticsStatus");
        if (status) status.textContent = "Live analytics is temporarily unavailable — retrying…";
      });
  }

  function start() {
    refresh();
    window.setInterval(function () {
      if (!document.hidden) refresh();
    }, 5000);
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden && failed) refresh();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
