// Sets the theme before the first paint; src/lib/theme.ts takes over once the panel has loaded.
(function () {
  var saved = null;
  try {
    saved = localStorage.getItem("tta-theme");
  } catch {
    // Storage is blocked: follow the device.
  }
  var dark = saved === "dark" || (saved !== "light" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
})();
