(function () {
  if (document.getElementById("lemph-yt-focus-toggle")) return;
  function applyClass(on) {
    document.documentElement.classList.toggle("lemph-yt-focus", !!on);
  }
  function stored() {
    try { return localStorage.getItem("lemph-yt-focus") === "1"; } catch (err) { return false; }
  }
  function hideShorts() {
    try {
      document.querySelectorAll('ytd-guide-entry-renderer a[title="Shorts"]').forEach(function (link) {
        var row = link.closest("ytd-guide-entry-renderer");
        if (row) row.style.display = "none";
      });
      document.querySelectorAll("ytd-rich-shelf-renderer[is-shorts]").forEach(function (shelf) {
        var section = shelf.closest("ytd-rich-section-renderer");
        if (section) section.style.display = "none";
        else shelf.style.display = "none";
      });
    } catch (err) {}
  }
  function addToggle() {
    if (!document.body || document.getElementById("lemph-yt-focus-toggle")) return;
    applyClass(stored());
    hideShorts();
    try {
      new MutationObserver(hideShorts).observe(document.body, { childList: true, subtree: true });
    } catch (err) {}
    var button = document.createElement("button");
    button.id = "lemph-yt-focus-toggle";
    button.type = "button";
    function label() {
      button.textContent = document.documentElement.classList.contains("lemph-yt-focus") ? "Focus: on" : "Focus: off";
      button.title = "YouTube Focus — hide or show distractions";
    }
    button.addEventListener("click", function (event) {
      event.preventDefault();
      var next = !document.documentElement.classList.contains("lemph-yt-focus");
      applyClass(next);
      try { localStorage.setItem("lemph-yt-focus", next ? "1" : "0"); } catch (err) {}
      label();
    });
    label();
    document.body.appendChild(button);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", addToggle, { once: true });
  else addToggle();
})();
