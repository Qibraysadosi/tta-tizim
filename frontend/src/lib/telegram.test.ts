import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

const NIGHT = { bg_color: "#17212b", text_color: "#f5f5f5", button_color: "#5288c1" };
const DAY = { bg_color: "#ffffff", secondary_bg_color: "#f1f1f1", text_color: "#000000", button_color: "#40a7e3" };

/** Invented, and not signed by anybody. */
const AZIZA = "user=%7B%22id%22%3A7000000001%7D&auth_date=1766380000&hash=ab%2Bcd";

const root = document.documentElement;
const address = () => window.location.pathname + window.location.search + window.location.hash;

const launchedWith = (params: Record<string, string>) =>
  new URLSearchParams({ tgWebAppVersion: "8.0", tgWebAppPlatform: "android", ...params }).toString();

/** The modules read the page once, when they are loaded: loading them again is what a reload does. */
async function reload() {
  vi.resetModules();
  return { ...(await import("./telegram")), ...(await import("./theme")) };
}

function open(path: string) {
  window.history.replaceState({ idx: 0 }, "", path);
  return reload();
}

const tell = (type: string, data: unknown) =>
  (globalThis as unknown as { Telegram: { WebView: { receiveEvent: (type: string, data: unknown) => void } } }).Telegram.WebView.receiveEvent(type, data);

beforeEach(() => vi.stubGlobal("TelegramWebviewProxy", { postEvent: vi.fn() }));
afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
  localStorage.clear();
  root.removeAttribute("style");
  window.history.replaceState(null, "", "/");
});

describe("the launch", () => {
  test("is taken out of the address, which people copy and share; the page and its filters stay", async () => {
    const { initData, isRecentApp } = await open(`/lidlar?period=30d#${launchedWith({ tgWebAppData: AZIZA })}`);
    expect(initData).toBe(AZIZA);
    expect(isRecentApp).toBe(true);
    expect(address()).toBe("/lidlar?period=30d");
    expect(window.history.state).toEqual({ idx: 0 });
  });

  test("survives a reload of the window, and nothing else can read it", async () => {
    await open(`/#${launchedWith({ tgWebAppData: AZIZA })}`);
    window.history.pushState({ idx: 1 }, "", "/voronka");
    expect((await reload()).initData).toBe(AZIZA);
    expect(localStorage).toHaveLength(0);
    expect(document.cookie).toBe("");
  });

  test("where the browser closes its storage the panel works, but a reload starts from nothing", async () => {
    const refuse = () => {
      throw new DOMException("denied", "SecurityError");
    };
    for (const method of ["getItem", "setItem", "removeItem"] as const) vi.spyOn(Storage.prototype, method).mockImplementation(refuse);
    expect((await open(`/#${launchedWith({ tgWebAppData: AZIZA })}`)).initData).toBe(AZIZA);
    expect((await reload()).initData).toBe("");
  });

  test("replaces the one before as a whole, also when Telegram does not say who has opened the panel", async () => {
    const first = await open(`/#${launchedWith({ tgWebAppData: AZIZA })}`);
    first.setSessionSource("cookie");
    const second = await open(`/#${launchedWith({})}`);
    expect(second.initData).toBe("");
    expect(second.sessionSource()).toBe("telegram");
    expect(JSON.stringify(Object.entries(sessionStorage))).not.toContain("7000000001");
  });

  test("in an ordinary browser opens nothing: anybody can put it into a link", async () => {
    vi.unstubAllGlobals();
    const { initData, sessionSource, setSessionSource } = await open(`/lidlar#${launchedWith({ tgWebAppData: AZIZA })}`);
    expect(initData).toBe("");
    expect(address()).toBe("/lidlar");
    expect(sessionStorage).toHaveLength(0);
    setSessionSource("none");
    expect(sessionSource()).toBe("cookie");
  });

  test("other parts after # are none of its business", async () => {
    await open(`/#${launchedWith({ tgWebAppData: AZIZA })}`);
    const { initData } = await open("/#main");
    expect(address()).toBe("/#main");
    expect(initData).toBe(AZIZA);
  });

  test.each([
    ["9.12", true],
    ["8.0", true],
    ["7.10", false],
    ["6.0", false],
    ["", false],
  ])("version %j: knows downloads and bars: %s", async (version, isRecent) => {
    expect((await open(`/#${launchedWith({ tgWebAppVersion: version })}`)).isRecentApp).toBe(isRecent);
  });
});

test("where the session comes from is remembered for a reload, not for the next launch", async () => {
  const { sessionSource, setSessionSource } = await open(`/#${launchedWith({ tgWebAppData: AZIZA })}`);
  expect(sessionSource()).toBe("telegram");
  setSessionSource("none");
  expect(sessionSource()).toBe("none");
  expect((await reload()).sessionSource()).toBe("none");
  expect((await open(`/#${launchedWith({ tgWebAppData: AZIZA })}`)).sessionSource()).toBe("telegram");
});

describe("the theme", () => {
  const inTelegram = `/#${launchedWith({ tgWebAppThemeParams: JSON.stringify(NIGHT) })}`;
  const isTelegrams = () => root.hasAttribute("data-telegram");

  test("inside Telegram the panel takes its colours and its dark scheme", async () => {
    (await open(inTelegram)).startTheme();
    expect(root.dataset.theme).toBe("dark");
    expect(isTelegrams()).toBe(true);
    expect(root.style.getPropertyValue("--ground")).toBe("#17212b");
  });

  test("a theme chosen by the user wins over Telegram, and the choice is remembered", async () => {
    const theme = await open(inTelegram);
    theme.startTheme();
    theme.setThemePreference("light");
    expect([root.dataset.theme, isTelegrams(), root.style.getPropertyValue("--ground")]).toEqual(["light", false, ""]);
    expect(localStorage.getItem("tta-theme")).toBe("light");
    tell("theme_changed", { theme_params: { ...NIGHT, bg_color: "#000000" } });
    expect(root.dataset.theme).toBe("light");

    theme.setThemePreference("auto");
    expect([root.dataset.theme, isTelegrams(), root.style.getPropertyValue("--ground")]).toEqual(["dark", true, "#000000"]);
  });

  test("follows when Telegram changes its own, also after a reload", async () => {
    (await open(inTelegram)).startTheme();
    tell("theme_changed", { theme_params: DAY });
    expect([root.dataset.theme, root.style.getPropertyValue("--ground")]).toEqual(["light", "#f1f1f1"]);
    for (const nonsense of [null, {}, { theme_params: null }, { theme_params: { bg_color: "red" } }]) tell("theme_changed", nonsense);
    expect(root.style.getPropertyValue("--ground")).toBe("#f1f1f1");

    root.removeAttribute("style");
    (await reload()).startTheme();
    expect([root.dataset.theme, root.style.getPropertyValue("--ground")]).toEqual(["light", "#f1f1f1"]);
  });

  test.each(["not json", "null", "[]", '{"bg_color":"#17212b"}', '{"bg_color":"red;}","text_color":"#fff","button_color":"#5288c1"}'])(
    "%s is no theme",
    async (json) => {
      (await open(`/#${launchedWith({ tgWebAppThemeParams: json })}`)).startTheme();
      expect([root.dataset.theme, isTelegrams(), root.getAttribute("style") ?? ""]).toEqual(["light", false, ""]);
    },
  );

  test("in a browser the device setting decides until the user chooses", async () => {
    vi.unstubAllGlobals();
    (await open("/")).startTheme();
    expect([root.dataset.theme, isTelegrams()]).toEqual(["light", false]);

    vi.spyOn(window, "matchMedia").mockImplementation(
      (query) => Object.assign(new EventTarget(), { matches: true, media: query, onchange: null }) as unknown as MediaQueryList,
    );
    (await open("/")).startTheme();
    expect(root.dataset.theme).toBe("dark");
    localStorage.setItem("tta-theme", "light");
    (await open("/")).startTheme();
    expect(root.dataset.theme).toBe("light");
  });
});
