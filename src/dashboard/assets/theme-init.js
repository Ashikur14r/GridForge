(function () {
  try {
    var saved = localStorage.getItem("gf-theme");
    if (saved === "dark" || saved === "light") {
      document.documentElement.setAttribute("data-theme", saved);
    }
  } catch (_err) {
    /* keep default light theme */
  }
})();
