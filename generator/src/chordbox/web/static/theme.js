// Runs before the page paints, so it never flashes the wrong theme.
// Same rule as lawrencepearce.au: saved choice, else the system setting.
(function () {
  var t;
  try { t = localStorage.getItem("theme"); } catch (e) {}
  if (t !== "light" && t !== "dark") {
    t = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  document.documentElement.dataset.theme = t;
})();
