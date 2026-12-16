(function () {
  if (document.getElementById("lemph-json-copy")) return;
  function looksJson(text) {
    var trimmed = String(text || "").trim();
    if (!trimmed || (trimmed[0] !== "{" && trimmed[0] !== "[")) return null;
    try { return JSON.parse(trimmed); } catch (err) { return null; }
  }
  function run() {
    var pres = document.querySelectorAll("body > pre");
    if (pres.length !== 1) return;
    var pre = pres[0];
    var parsed = looksJson(pre.textContent);
    if (!parsed) return;
    var pretty = JSON.stringify(parsed, null, 2);
    document.documentElement.classList.add("lemph-json-page");
    var view = document.createElement("pre");
    view.id = "lemph-json-view";
    view.textContent = pretty;
    document.body.textContent = "";
    document.body.appendChild(view);
    var button = document.createElement("button");
    button.id = "lemph-json-copy";
    button.type = "button";
    button.textContent = "Copy JSON";
    button.addEventListener("click", function () {
      function done(label) {
        button.textContent = label;
        window.setTimeout(function () { button.textContent = "Copy JSON"; }, 1400);
      }
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(pretty).then(function () { done("Copied"); }, function () { done("Copy failed"); });
        } else {
          done("Copy unavailable");
        }
      } catch (err) {
        done("Copy unavailable");
      }
    });
    document.body.appendChild(button);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run, { once: true });
  else run();
})();
