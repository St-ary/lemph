(function () {
  if (document.getElementById("lemph-ext-page-tools")) return;
  function addButton() {
    if (document.getElementById("lemph-ext-page-tools") || !document.body) return;
    var button = document.createElement("button");
    button.id = "lemph-ext-page-tools";
    button.type = "button";
    button.textContent = "Copy page title";
    button.title = "Lemph Page Tools extension";
    button.addEventListener("click", function (event) {
      event.preventDefault();
      event.stopPropagation();
      var title = document.title || location.href;
      function show(label) {
        button.textContent = label;
        window.setTimeout(function () { button.textContent = "Copy page title"; }, 1600);
      }
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(title).then(function () { show("Copied title"); }, function () { show("Title: " + title.slice(0, 40)); });
        } else {
          show("Title: " + title.slice(0, 40));
        }
      } catch (err) {
        show("Title: " + title.slice(0, 40));
      }
    });
    document.body.appendChild(button);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", addButton, { once: true });
  else addButton();
})();
