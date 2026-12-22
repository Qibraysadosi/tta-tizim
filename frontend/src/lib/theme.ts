/**
 * Light and dark theme.
 *
 * "auto" follows Telegram's theme inside Telegram and the device setting elsewhere. The choice is a preference of
 * this device, so it lives in the browser, not on the server. public/theme-init.js repeats the first step before
 * the page is painted, otherwise a dark panel would flash white while it loads.
 */
import { readPreference, writePreference } from "./storage";
import { keepTheme, readTheme } from "./telegram";
import { onEvent } from "./telegram-bridge";
import { telegramPalette } from "./telegram-theme";

export type ThemePreference = "auto" | "light" | "dark";

const THEME_KEY = "tta-theme";

const root = document.documentElement;
const deviceDark = window.matchMedia("(prefers-color-scheme: dark)");
const listeners = new Set<() => void>();

/** null outside of Telegram. */
let telegram = telegramPalette(readTheme());

function savedPreference(): ThemePreference {
  const saved = readPreference(THEME_KEY);
  return saved === "light" || saved === "dark" ? saved : "auto";
}

let preference = savedPreference();

function apply(): void {
  const automatic = telegram?.scheme ?? (deviceDark.matches ? "dark" : "light");
  const isTelegrams = preference === "auto" && telegram !== null;
  root.dataset.theme = preference === "auto" ? automatic : preference;
  root.toggleAttribute("data-telegram", isTelegrams);
  for (const [name, colour] of Object.entries(telegram?.tokens ?? {})) {
    if (isTelegrams) root.style.setProperty(name, colour);
    else root.style.removeProperty(name);
  }
  // The browser paints its own bars in the colour of our top bar.
  const sheet = getComputedStyle(root).getPropertyValue("--sheet").trim();
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", sheet);
}

/** Called once before the first render. */
export function startTheme(): void {
  apply();
  deviceDark.addEventListener("change", apply);
  onEvent("theme_changed", (data) => {
    const { theme_params: theme } = (data ?? {}) as { theme_params?: unknown };
    const palette = telegramPalette(theme);
    if (!palette) return;
    telegram = palette;
    keepTheme(theme);
    apply();
  });
}

export function getThemePreference(): ThemePreference {
  return preference;
}

export function setThemePreference(next: ThemePreference): void {
  preference = next;
  writePreference(THEME_KEY, next);
  apply();
  for (const listener of listeners) listener();
}

export function subscribeTheme(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
