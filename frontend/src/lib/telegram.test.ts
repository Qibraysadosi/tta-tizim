import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { isDarkColour, themeVariables } from "./telegram";

const NIGHT = { bg_color: "#17212b", text_color: "#f5f5f5", button_color: "#5288c1" };

/** theme.ts and telegram.ts read the page once, when they are loaded: every test loads them anew. */
async function openPanel(hash: string, saved?: string) {
  vi.resetModules();
  window.location.hash = hash;
  localStorage.clear();
  if (saved) localStorage.setItem("tta-theme", saved);
  const theme = await import("./theme");
  theme.startTheme();
  return theme;
}

const root = document.documentElement;
const inTelegram = `tgWebAppData=x&tgWebAppThemeParams=${encodeURIComponent(JSON.stringify(NIGHT))}`;

beforeEach(() => root.removeAttribute("style"));
afterEach(() => (window.location.hash = ""));

test("only real colours become variables", () => {
  const json = JSON.stringify({ ...NIGHT, hint_color: "red; background: url(//evil)", "x}y": "#ffffff", size: 5 });
  expect(themeVariables(json)).toEqual({
    "--tg-theme-bg-color": "#17212b",
    "--tg-theme-text-color": "#f5f5f5",
    "--tg-theme-button-color": "#5288c1",
  });
  expect(themeVariables("not json")).toEqual({});
  expect(themeVariables(null)).toEqual({});
});

test("tells dark backgrounds from light ones", () => {
  expect(["#17212b", "#000000", "#212121"].map(isDarkColour)).toEqual([true, true, true]);
  expect(["#ffffff", "#f0f0f0", "#eaf2f3"].map(isDarkColour)).toEqual([false, false, false]);
});

test("inside Telegram the panel takes its colours and its dark scheme", async () => {
  await openPanel(inTelegram);
  expect(root.dataset.theme).toBe("dark");
  expect(root.hasAttribute("data-telegram")).toBe(true);
  expect(root.style.getPropertyValue("--tg-theme-bg-color")).toBe("#17212b");
});

test("a theme chosen by the user wins over Telegram, and the choice is remembered", async () => {
  const theme = await openPanel(inTelegram);
  theme.setThemePreference("light");
  expect(root.dataset.theme).toBe("light");
  expect(root.hasAttribute("data-telegram")).toBe(false);
  expect(localStorage.getItem("tta-theme")).toBe("light");

  theme.setThemePreference("auto");
  expect(root.dataset.theme).toBe("dark");
  expect(root.hasAttribute("data-telegram")).toBe(true);
});

test("in a browser the device setting decides until the user chooses", async () => {
  await openPanel("");
  expect(root.dataset.theme).toBe("light");
  expect(root.hasAttribute("data-telegram")).toBe(false);

  vi.spyOn(window, "matchMedia").mockImplementation(
    (query) => Object.assign(new EventTarget(), { matches: true, media: query, onchange: null }) as unknown as MediaQueryList,
  );
  await openPanel("");
  expect(root.dataset.theme).toBe("dark");
  await openPanel("", "light");
  expect(root.dataset.theme).toBe("light");
});
