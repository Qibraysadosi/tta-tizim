// Sets the theme before the first paint; src/lib/theme.ts takes over once the panel has loaded.
(function () {
  var dark = matchMedia("(prefers-color-scheme: dark)").matches;
  try {
    // Inside Telegram its own background decides, judged as in src/lib/telegram-theme.ts. After a reload the launch is
    // no longer in the address but where src/lib/telegram.ts has kept it.
    var launch = location.hash.includes("tgWebApp") ? location.hash.slice(1) : sessionStorage.getItem("tta-telegram");
    var colours = JSON.parse(new URLSearchParams(launch).get("tgWebAppThemeParams"));
    var rgb = /^#(..)(..)(..)$/.exec(colours.bg_color).slice(1).map((part) => parseInt(part, 16));
    dark = Math.sqrt(0.299 * rgb[0] ** 2 + 0.587 * rgb[1] ** 2 + 0.114 * rgb[2] ** 2) < 120;
  } catch {
    // An ordinary browser: the device decides.
  }
  try {
    var saved = localStorage.getItem("tta-theme");
    if (saved === "dark" || saved === "light") dark = saved === "dark";
  } catch {
    // Storage is blocked: no choice was saved.
  }
  document.documentElement.dataset.theme = dark ? "dark" : "light";
})();
