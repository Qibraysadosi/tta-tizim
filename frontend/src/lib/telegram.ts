/**
 * What Telegram tells the page when the panel is opened as a Mini App.
 *
 * Launch parameters arrive in the address after `#` (tgWebAppData, tgWebAppThemeParams, …), so no script from
 * telegram.org is needed. They are read once, at start: the first navigation inside the panel removes them.
 *
 * Seam for Mini App sign-in (TZ 4.16): `launchParams.get("tgWebAppData")` is the signed `initData`, and
 * `restoreSession()` in src/api/auth.ts is the place that should send it to POST /api/auth/telegram.
 */
export const launchParams = new URLSearchParams(window.location.hash.slice(1));

const isColour = (value: unknown): value is string => typeof value === "string" && /^#[0-9a-f]{6}$/i.test(value);

/** `{"bg_color":"#17212b"}` -> `{ "--tg-theme-bg-color": "#17212b" }`; anything that is not a colour is dropped. */
export function themeVariables(json: string | null): Record<string, string> {
  if (!json) return {};
  try {
    const colours = Object.entries(JSON.parse(json) as Record<string, unknown>).filter(
      (entry): entry is [string, string] => /^[a-z_]+$/.test(entry[0]) && isColour(entry[1]),
    );
    return Object.fromEntries(colours.map(([name, colour]) => [`--tg-theme-${name.replaceAll("_", "-")}`, colour]));
  } catch {
    return {};
  }
}

/** True when a #rrggbb colour is dark, by perceived brightness (the same formula Telegram uses). */
export function isDarkColour(hex: string): boolean {
  const [red = 0, green = 0, blue = 0] = [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16));
  return Math.sqrt(0.299 * red ** 2 + 0.587 * green ** 2 + 0.114 * blue ** 2) < 120;
}

/** Colours that tokens.css needs; with any of them missing our own theme is used. */
const REQUIRED = ["--tg-theme-bg-color", "--tg-theme-text-color", "--tg-theme-button-color"];

/**
 * Publishes Telegram's colours as CSS variables and returns the matching scheme,
 * or null when the panel is open in an ordinary browser.
 */
export function readTelegramScheme(root: HTMLElement): "light" | "dark" | null {
  const variables = themeVariables(launchParams.get("tgWebAppThemeParams"));
  const background = variables["--tg-theme-bg-color"];
  if (!background || REQUIRED.some((name) => !(name in variables))) return null;
  for (const [name, colour] of Object.entries(variables)) root.style.setProperty(name, colour);
  return isDarkColour(background) ? "dark" : "light";
}
