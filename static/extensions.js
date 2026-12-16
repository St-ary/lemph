/* Lemph extension store — catalog rendering. */
(function () {
  "use strict";

  var list = document.getElementById("storeList");
  var status = document.getElementById("storeStatus");
  var count = document.getElementById("storeCount");
  var updated = document.getElementById("storeUpdated");

  function fmtBytes(bytes) {
    var value = Number(bytes) || 0;
    if (value < 1024) return value + " B";
    if (value < 1024 * 1024) return (value / 1024).toFixed(1) + " KB";
    return (value / (1024 * 1024)).toFixed(1) + " MB";
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function render(items, data) {
    list.textContent = "";
    if (!items.length) {
      status.textContent = "";
      list.appendChild(el("div", "store-error", "No extensions are available right now."));
      return;
    }
    if (count) {
      count.textContent = items.length + " checked extension" + (items.length === 1 ? "" : "s");
    }
    if (updated && data && data.updatedAt) {
      updated.textContent = "Updated " + data.updatedAt;
    }
    items.forEach(function (item) {
      var card = el("article", "ext-card");
      var top = el("div", "ext-top");
      var icon = el("span", "ext-icon");
      icon.innerHTML = '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.6 3.2a1.7 1.7 0 0 1 3.4 0c0 .5-.2.8-.2 1.2h2.7a1 1 0 0 1 1 1v2.4c.4 0 .7-.2 1.2-.2a1.7 1.7 0 0 1 0 3.4c-.5 0-.8-.2-1.2-.2v2.5a1 1 0 0 1-1 1h-2.4c0 .4.2.7.2 1.2a1.7 1.7 0 0 1-3.4 0c0-.5.2-.8.2-1.2H4.7a1 1 0 0 1-1-1v-2.4c.4 0 .7.2 1.2.2a1.7 1.7 0 0 1 0-3.4c.5 0 .8.2 1.2.2V5.4a1 1 0 0 1 1-1h.7c0-.4-.2-.7-.2-1.2Z"/></svg>';
      var head = el("div");
      head.appendChild(el("h3", "ext-title", item.name + " " + (item.version ? "v" + item.version : "")));
      head.appendChild(el("p", "ext-sub", (item.author || "Lemph") + " · " + (item.category || "Extension")));
      top.appendChild(icon);
      top.appendChild(head);
      card.appendChild(top);
      card.appendChild(el("p", "ext-desc", item.description || "No description."));

      var badges = el("ul", "ext-badges");
      badges.appendChild(el("li", "checked", "✓ Checked"));
      (item.matches || []).slice(0, 2).forEach(function (match) {
        badges.appendChild(el("li", "", match));
      });
      card.appendChild(badges);

      if (item.permissions && item.permissions.length) {
        var perm = el("p", "ext-section");
        var strong = el("strong", "", "Permissions: ");
        perm.appendChild(strong);
        perm.appendChild(document.createTextNode(item.permissions.join(" · ")));
        card.appendChild(perm);
      }

      if (item.checks && item.checks.length) {
        var details = el("details", "ext-checks");
        details.appendChild(el("summary", "", "Checks: " + item.checks.length + " passed"));
        var ul = el("ul");
        item.checks.forEach(function (check) { ul.appendChild(el("li", "", check)); });
        details.appendChild(ul);
        card.appendChild(details);
      }

      var foot = el("div", "ext-foot");
      foot.appendChild(el("span", "ext-size", fmtBytes(item.size) + " · bundle JSON"));
      var link = el("a", "ext-download", "Download bundle");
      link.href = "/api/extensions/" + encodeURIComponent(item.id);
      link.setAttribute("download", item.id + ".json");
      foot.appendChild(link);
      card.appendChild(foot);
      list.appendChild(card);
    });
  }

  fetch("/api/extensions", { headers: { Accept: "application/json" }, cache: "no-store" })
    .then(function (res) {
      if (!res.ok) throw new Error("Store request failed (" + res.status + ")");
      return res.json();
    })
    .then(function (data) {
      var items = Array.isArray(data.extensions) ? data.extensions : [];
      status.textContent = "";
      render(items, data);
    })
    .catch(function (err) {
      if (count) count.textContent = "Store unavailable";
      status.textContent = "Could not load the extension store. " + (err && err.message ? err.message : "");
    });
})();
