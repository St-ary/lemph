/* Set the color theme before first paint and follow OS changes until the user picks one. */
(function () {
  function storedTheme() {
    try {
      var stored = localStorage.getItem("lemph-theme");
      return stored === "light" || stored === "dark" ? stored : "";
    } catch (err) {
      return "";
    }
  }
  var media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme === "dark" ? "#202124" : "#ffffff");
  }
  function currentTheme() {
    var stored = storedTheme();
    if (stored) return stored;
    return media && media.matches ? "dark" : "light";
  }
  applyTheme(currentTheme());
  if (media) {
    var onChange = function () {
      if (!storedTheme()) applyTheme(currentTheme());
    };
    if (media.addEventListener) media.addEventListener("change", onChange);
    else if (media.addListener) media.addListener(onChange);
  }
})();
