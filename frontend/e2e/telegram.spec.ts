/** The panel as a Mini App (TZ 4.16): the real backend, and in place of the Telegram apps support/telegram.ts. */
import { type APIRequestContext, type BrowserContext, expect, type Page, test as base } from "@playwright/test";
import type { components } from "../src/api/schema";
import { saveScreenshot } from "./support/screenshot";
import { launchParams, TelegramApp, THEMES } from "./support/telegram";

type Schemas = components["schemas"];

const PASSWORD = process.env.E2E_PASSWORD ?? "demo-parol-2026";

/** Telegram users who do not exist. */
const [BOSS, WORKER, STRANGER] = [7_000_000_001, 7_000_000_002, 7_000_000_123_456];

/** The administrator at a computer: links accounts and reads the trail, with cookies of their own. */
class Office {
  private constructor(
    private readonly api: APIRequestContext,
    private readonly headers: Record<string, string>,
  ) {}

  static async open(api: APIRequestContext, login = "admin"): Promise<Office> {
    const answer = await api.post("/api/auth/login", { data: { login, password: PASSWORD } });
    expect(answer.status()).toBe(200);
    const { access_token: token } = (await answer.json()) as Schemas["SessionOut"];
    return new Office(api, { Authorization: `Bearer ${token}` });
  }

  async get<Answer>(path: string): Promise<Answer> {
    const answer = await this.api.get(path, { headers: this.headers });
    expect(answer.status(), path).toBe(200);
    return (await answer.json()) as Answer;
  }

  /** The newest lines of the trail, the newest first. */
  async trail(count: number) {
    return (await this.get<Schemas["Page_AuditEntry_"]>(`/api/audit?page_size=${count}`)).items;
  }

  async post(path: string, data: unknown): Promise<void> {
    expect((await this.api.post(path, { data, headers: this.headers })).ok(), path).toBe(true);
  }

  /** Links the account of the demo with this login to a Telegram user, or takes the link away. */
  async link(login: string, telegramId: number | null): Promise<void> {
    const users = await this.get<Schemas["UserOut"][]>("/api/users");
    const id = users.find((user) => user.login === login)?.id ?? 0;
    const answer = await this.api.patch(`/api/users/${id}`, { data: { telegram_id: telegramId }, headers: this.headers });
    expect(answer.status()).toBe(200);
  }
}

const test = base.extend<{ office: Office; telegram: TelegramApp; strict: undefined }>({
  /** Every test starts with the same two accounts linked. */
  office: [
    async ({ playwright, baseURL }, use) => {
      const api = await playwright.request.newContext({ baseURL });
      const office = await Office.open(api);
      await office.link("rahbar", BOSS);
      await office.link("operator", WORKER);
      await use(office);
      await api.dispose();
    },
    { auto: true },
  ],
  telegram: async ({ page }, provide) => {
    await provide(await TelegramApp.install(page));
  },
  /** Every test also fails on a console error, on a violation of the content policy and on a call to another site. */
  strict: [
    async ({ context, baseURL }, use) => {
      const problems: string[] = [];
      context.on("weberror", (error) => problems.push(error.error().message));
      context.on("console", (message) => {
        // Refusals are part of these tests: by the server, and of the clipboard in a frame.
        const isRefusal = /^(Failed to load resource|Permissions policy violation: The Clipboard API)/.test(message.text());
        if (message.type() === "error" && !isRefusal) problems.push(message.text());
      });
      context.on("request", (request) => {
        const url = request.url();
        const isOurs = url.startsWith(baseURL ?? "") || /^(data:|blob:|tel:|https:\/\/web\.telegram\.org\/)/.test(url);
        if (!isOurs) problems.push(`external request: ${url}`);
        if (decodeURIComponent(url).includes("hash=")) problems.push(`launch data in an address: ${url}`);
      });
      await use(undefined);
      expect(problems).toEqual([]);
    },
    { auto: true },
  ],
});

const title = (page: Page, name: string) => expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
const menu = (page: Page) => page.getByRole("navigation", { name: "Asosiy menyu" });
const openProfile = (page: Page) => page.getByRole("button", { name: /^Profil/ }).click();

async function signInWithPassword(page: Page, login: string) {
  await page.getByRole("link", { name: "Login va parol bilan kirish" }).click();
  await page.getByLabel("Login").fill(login);
  await page.getByLabel("Parol", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Kirish" }).click();
}

/** Another window of the same app on the same phone: storage and cookies are shared by all accounts of Telegram there. */
async function newWindow(context: BrowserContext) {
  const page = await context.newPage();
  return { page, telegram: await TelegramApp.install(page) };
}

test.describe("getting in", () => {
  test("a linked user needs no password, and nothing secret stays in the address", async ({ page, context, office, telegram }) => {
    await telegram.open({ user: BOSS }, "/lidlar?period=30d");
    await title(page, "Lidlar");
    await expect(page.getByRole("button", { name: "Profil: Demo rahbar" })).toBeVisible();
    expect(page.url()).toMatch(/\/lidlar\?period=30d$/);
    expect(await context.cookies()).toEqual([]);
    expect(telegram.events.slice(0, 2)).toEqual(["web_app_ready", "web_app_expand"]);

    // It survives moving about and a reload, with the colours of Telegram.
    await menu(page).getByRole("link", { name: "Operatorlar" }).click();
    await title(page, "Operatorlar");
    await page.reload();
    await title(page, "Operatorlar");
    await expect(page.locator("html")).toHaveAttribute("data-telegram", "");
    expect((await office.trail(1))[0]).toMatchObject({ action: "login", detail: { via: "telegram" } });
  });

  test("a session that has ended goes on by itself, without a word", async ({ page, playwright, baseURL, office, telegram }) => {
    await telegram.open({ user: BOSS });
    await title(page, "Bosh sahifa");
    const sessions = page.waitForRequest("**/api/auth/telegram");
    // The same account at a computer: "sign out everywhere" ends the access token of the Mini App at once.
    const computer = await playwright.request.newContext({ baseURL });
    await (await Office.open(computer, "rahbar")).post("/api/auth/logout-everywhere", {});
    await computer.dispose();
    await menu(page).getByRole("link", { name: "Lidlar" }).click();
    await title(page, "Lidlar");
    expect((await sessions).headers().authorization).toMatch(/^Bearer /);
    await expect(page.getByRole("alert")).toHaveCount(0);
    expect((await office.trail(2)).map(({ action }) => action)).toEqual(["login", "logout_everywhere"]);
  });

  test("an unknown user gets the number for the administrator, who links it", async ({ page, office, telegram }) => {
    await telegram.open({ user: STRANGER }, "/voronka");
    await title(page, "Telegram hisobingiz ulanmagan");
    await expect(page.getByText(String(STRANGER), { exact: true })).toBeVisible();
    if (process.env.E2E_SHOTS) await saveScreenshot(page, "01-kirish-telegram-ulanmagan");
    await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
    await page.getByRole("button", { name: "Nusxalash" }).click();
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(String(STRANGER));

    await office.link("rahbar", STRANGER);
    await page.getByRole("button", { name: "Qayta tekshirish" }).click();
    await title(page, "Voronka");
  });

  test("old data, data of another bot, no data: each has its own explanation, and the password always works", async ({ page, telegram }) => {
    await telegram.open({ user: BOSS, hoursAgo: 25 });
    await title(page, "Panel uzoq vaqt ochiq turdi");
    if (process.env.E2E_SHOTS) await saveScreenshot(page, "01-kirish-telegram-eskirgan");
    await page.getByRole("button", { name: "Panelni yopish" }).click();
    expect(telegram.events).toContain("web_app_close");

    await telegram.open({ user: BOSS, token: "1000000002:another-bot" });
    await title(page, "Telegram orqali kirish noto'g'ri sozlangan");
    await telegram.open({});
    await title(page, "Telegram kim ekaningizni aytmadi");
    await signInWithPassword(page, "rahbar");
    await title(page, "Bosh sahifa");
    // The cookie of this password serves the window it was typed in.
    await page.reload();
    await title(page, "Bosh sahifa");
    await expect(page.getByRole("button", { name: "Profil: Demo rahbar" })).toBeVisible();
  });

  test("a server without a bot says so", async ({ page, telegram }) => {
    await page.route("**/api/auth/telegram", (route) =>
      route.fulfill({ status: 503, json: { detail: { code: "telegram_not_configured", params: {} } } }),
    );
    await telegram.open({ user: BOSS });
    await title(page, "Telegram orqali kirish yoqilmagan");
    await signInWithPassword(page, "operator");
    await title(page, "Bosh sahifa");
  });
});

test.describe("several people at one phone", () => {
  test("each Telegram user sees their own panel, whoever has signed in before", async ({ page, context, telegram }) => {
    await telegram.open({ user: STRANGER });
    await signInWithPassword(page, "admin");
    await title(page, "Bosh sahifa");
    expect((await context.cookies()).map(({ name }) => name)).toEqual(["tta_refresh"]);

    const worker = await newWindow(context);
    await worker.telegram.open({ user: WORKER }, "/lidlar");
    await title(worker.page, "Lidlar");
    await expect(worker.page.getByRole("button", { name: "Profil: Demo operator" })).toBeVisible();
    await expect(menu(worker.page).getByRole("link", { name: "Voronka" })).toHaveCount(0);

    const stranger = await newWindow(context);
    await stranger.telegram.open({ user: STRANGER + 1 }, "/lidlar");
    await title(stranger.page, "Telegram hisobingiz ulanmagan");
    const nobody = await newWindow(context);
    await nobody.telegram.open({}, "/lidlar");
    await title(nobody.page, "Telegram kim ekaningizni aytmadi");
  });

  test("another launch in the same window starts anew", async ({ page, telegram }) => {
    await telegram.open({ user: BOSS });
    await title(page, "Bosh sahifa");
    await expect(page.getByRole("button", { name: "Profil: Demo rahbar" })).toBeVisible();
    // Only the part after # differs from the address that is open, so the browser itself would load nothing.
    await telegram.open({ user: WORKER });
    await expect(page.getByRole("button", { name: "Profil: Demo operator" })).toBeVisible();
    expect(page.url()).not.toContain("#");
  });

  test("signing out lasts for this window; Telegram signs in again when it opens the panel anew", async ({ page, context, office, telegram }) => {
    await telegram.open({ user: BOSS }, "/lidlar");
    await title(page, "Lidlar");
    await openProfile(page);
    await page.getByRole("button", { name: "Chiqish" }).click();
    await title(page, "Paneldan chiqdingiz");
    if (process.env.E2E_SHOTS) await saveScreenshot(page, "01-kirish-telegram-chiqilgan");
    await expect(menu(page)).toHaveCount(0);
    await page.reload();
    await title(page, "Paneldan chiqdingiz");
    await page.getByRole("button", { name: "Telegram orqali kirish" }).click();
    await title(page, "Lidlar");
    expect((await office.trail(3)).map(({ action }) => action)).toEqual(["login", "logout", "login"]);

    const next = await newWindow(context);
    await next.telegram.open({ user: BOSS });
    await title(next.page, "Bosh sahifa");
  });
});

test.describe("files", () => {
  test("the app gets a link that downloads the document without a session", async ({ page, playwright, baseURL, office, telegram }) => {
    await telegram.open({ user: BOSS }, "/hisobotlar");
    await page.getByRole("button", { name: "PDF yuklab olish: Kunlik xulosa" }).click();
    const offer = await telegram.told<{ url: string; file_name: string }>("web_app_request_file_download");
    expect(offer.file_name).toMatch(/^Kunlik xulosa \d\d\.\d\d\.2026\.pdf$/);
    expect(offer.url).toMatch(new RegExp(`^${baseURL ?? ""}/api/reports/link/`));
    await expect(page.getByText(`Fayl tayyor: ${offer.file_name}.`)).toBeVisible();

    const app = await playwright.request.newContext();
    const size = Number((await app.head(offer.url)).headers()["content-length"]);
    const file = await app.get(offer.url);
    expect(file.status()).toBe(200);
    const content = await file.body();
    expect([content.subarray(0, 5).toString(), content.length]).toEqual(["%PDF-", size]);
    expect(file.headers()["content-disposition"]).toContain(`attachment; filename="${offer.file_name}"`);
    expect((await app.get(`${offer.url}x`)).status()).toBe(410);
    await app.dispose();
    expect((await office.trail(1))[0]).toMatchObject({ action: "report_downloaded", detail: { file_name: offer.file_name } });
  });

  test("an older app opens the link in the browser", async ({ page, office, telegram }) => {
    await office.post("/api/reports", { kind: "daily_pdf", day: "2026-12-20" });
    await telegram.open({ user: BOSS, version: "7.10" }, "/hisobotlar");
    await page.getByRole("button", { name: "Yuklab olish: Kunlik xulosa 20.12.2026.pdf" }).first().click();
    const { url } = await telegram.told<{ url: string }>("web_app_open_link");
    expect(url).toContain("/api/reports/link/");
    expect(telegram.events.join()).not.toContain("web_app_request");
  });
});

test.describe("a part of Telegram", () => {
  test("its button and the one of the phone go back: from a window, from a page, and then they close the panel", async ({ page, telegram }) => {
    const isBackShown = () => telegram.told<{ is_visible: boolean }>("web_app_setup_back_button").then((data) => data.is_visible);
    await telegram.open({ user: BOSS });
    await title(page, "Bosh sahifa");
    await page.getByRole("button", { name: "Filtr", exact: true }).click();
    const sheet = page.getByRole("dialog", { name: "Filtrlar" });
    await expect(sheet).toBeVisible();
    await expect.poll(isBackShown).toBe(true);
    await telegram.tell("back_button_pressed");
    await expect(sheet).toBeHidden();
    await expect.poll(isBackShown).toBe(false);

    await menu(page).getByRole("link", { name: "Lidlar" }).click();
    await title(page, "Lidlar");
    await expect.poll(isBackShown).toBe(true);
    await telegram.tell("back_button_pressed");
    await title(page, "Bosh sahifa");
    await expect.poll(isBackShown).toBe(false);
  });

  test("the menu stands above the bar of the phone, and the page follows a change of theme", async ({ page, telegram }) => {
    await telegram.open({ user: BOSS, platform: "ios", theme: THEMES.iphoneNight });
    await title(page, "Bosh sahifa");
    await telegram.tell("safe_area_changed", { top: 0, bottom: 34, left: 0, right: 0 });
    await telegram.tell("content_safe_area_changed", { top: 0, bottom: 0, left: 0, right: 0 });
    const lowest = () =>
      menu(page).evaluate((element) => {
        const bottoms = [...element.querySelectorAll("a, button")].map((slot) => slot.getBoundingClientRect().bottom);
        return window.innerHeight - Math.max(...bottoms);
      });
    expect(await lowest()).toBe(34);

    const background = () => page.evaluate(() => getComputedStyle(document.body.parentElement ?? document.body).backgroundColor);
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    expect(await background()).toBe("rgb(28, 28, 29)");
    await telegram.tell("theme_changed", { theme_params: THEMES.androidDay });
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    expect(await background()).toBe("rgb(240, 240, 240)");
    // The next first picture is already in the new colours.
    await page.route(/\/assets\/index-.*\.js/, (route) => route.abort());
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    await page.unroute(/\/assets\/index-.*\.js/);
  });

  test("the keyboard does not cover the field, and the menu does not lie on the keyboard", async ({ page, telegram }) => {
    await telegram.open({ user: BOSS }, "/lidlar");
    const search = page.getByRole("searchbox");
    await expect(search).toBeVisible();
    await search.click();
    await page.setViewportSize({ width: 390, height: 430 }); // the app makes the page shorter
    await expect(menu(page)).toBeHidden();
    await expect(search).toBeInViewport({ ratio: 1 });
    await expect(search).toBeFocused();
    await search.fill("Karimova");
    await page.setViewportSize({ width: 390, height: 780 });
    await expect(menu(page)).toBeVisible();
  });

  test("a tap on a phone number is left to the app, and the panel stays where it is", async ({ page, office, telegram }) => {
    const { items } = await office.get<Schemas["LeadPage"]>("/api/leads?page_size=50");
    const lead = items.find(({ phone }) => phone?.startsWith("+998"));
    await telegram.open({ user: BOSS }, `/lidlar/${lead?.id ?? 0}`);
    const number = page.locator(`a[href="tel:${lead?.phone ?? ""}"]`).first();
    const call = page.waitForRequest(/^tel:/);
    await number.click();
    expect((await call).url()).toBe(`tel:${lead?.phone ?? ""}`);
    await expect(number).toBeVisible();
    expect(page.url()).toMatch(new RegExp(`/lidlar/${lead?.id ?? 0}$`));
  });
});

test.describe("Telegram Web", () => {
  test.use({ viewport: { width: 1280, height: 800 } });

  /** A page of another site that shows the panel in a frame and writes down what it is told. */
  async function showInFrame(page: Page, site: string, address: string) {
    await page.route(`${site}/**`, (route) =>
      route.fulfill({
        contentType: "text/html",
        body: `<!doctype html><title>k</title><style>body{margin:0;background:#0e1621}iframe{display:block;margin:40px auto;width:420px;height:680px;border:0}</style>
          <script>window.told = []; addEventListener("message", ({ data, origin }) => told.push([origin, JSON.parse(data)]));</script>
          <iframe sandbox="allow-scripts allow-same-origin allow-popups allow-forms allow-modals" src="${address}"></iframe>`,
      }),
    );
    await page.goto(`${site}/k/`);
    return page.frameLocator("iframe");
  }
  const TELEGRAM_WEB = "https://web.telegram.org";

  test("no cookie reaches the frame, and none is needed", async ({ page, context, baseURL }) => {
    // The same browser has an administrator signed in at the panel's own address.
    await page.goto("/");
    await page.getByLabel("Login").fill("admin");
    await page.getByLabel("Parol", { exact: true }).fill(PASSWORD);
    await page.getByRole("button", { name: "Kirish" }).click();
    await title(page, "Bosh sahifa");
    expect(await context.cookies()).toHaveLength(1);
    const cookies: string[] = [];
    page.on("request", (request) => {
      if (request.url().includes("/api/")) void request.allHeaders().then((headers) => cookies.push(headers.cookie ?? ""));
    });

    const params = launchParams({ user: WORKER, platform: "weba", theme: THEMES.computerNight });
    const frame = await showInFrame(page, TELEGRAM_WEB, `${baseURL ?? ""}/lidlar#${params.replaceAll("&", "&amp;")}`);
    await expect(frame.getByRole("heading", { level: 1, name: "Lidlar" })).toBeVisible();
    await expect(frame.getByRole("button", { name: "Profil: Demo operator" })).toBeVisible();
    await frame.getByRole("link", { name: "Operatorlar" }).click();
    await expect(frame.getByRole("heading", { level: 1, name: "Operatorlar" })).toBeVisible();
    expect(cookies.length).toBeGreaterThan(3);
    expect(new Set(cookies)).toEqual(new Set([""]));

    type Told = [origin: string, event: { eventType: string }];
    const told = await page.evaluate(() => (window as unknown as { told: Told[] }).told);
    expect(told.map(([, { eventType }]) => eventType)).toEqual([
      "web_app_ready",
      "web_app_expand",
      "web_app_setup_swipe_behavior",
      "web_app_request_safe_area",
      "web_app_request_content_safe_area",
      "web_app_setup_back_button", // not yet
      "web_app_setup_back_button", // to the page before
    ]);

    // Telegram Web answers with messages. Only its own page is believed.
    const say = (theme: object) =>
      page.evaluate((params) => {
        const message = JSON.stringify({ eventType: "theme_changed", eventData: { theme_params: params } });
        document.querySelector("iframe")?.contentWindow?.postMessage(message, "*");
      }, theme);
    await expect(frame.locator("html")).toHaveAttribute("data-theme", "dark");
    await say(THEMES.androidDay);
    await expect(frame.locator("html")).toHaveAttribute("data-theme", "light");
  });

  test("the number of an unknown user can be copied, although the frame has no right to the clipboard", async ({ page, context, baseURL }) => {
    await context.grantPermissions(["clipboard-read"], { origin: TELEGRAM_WEB });
    const params = launchParams({ user: STRANGER, platform: "weba" });
    const frame = await showInFrame(page, TELEGRAM_WEB, `${baseURL ?? ""}/#${params.replaceAll("&", "&amp;")}`);
    await frame.getByRole("button", { name: "Nusxalash" }).click();
    await expect(frame.getByRole("button", { name: "Nusxalandi" })).toBeVisible();
    await page.bringToFront();
    await page.locator("body").click({ position: { x: 5, y: 5 } }); // only the page with the focus may read
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(String(STRANGER));
  });

  test("a file goes to the page around the frame, which may read it", async ({ page, baseURL }) => {
    const params = launchParams({ user: BOSS, platform: "weba" });
    const frame = await showInFrame(page, TELEGRAM_WEB, `${baseURL ?? ""}/hisobotlar#${params.replaceAll("&", "&amp;")}`);
    await frame.getByRole("button", { name: "PDF yuklab olish: Kunlik xulosa" }).click();
    const offered = () =>
      page.evaluate(() => {
        const { told } = window as unknown as { told: [string, { eventType: string; eventData: { url: string } }][] };
        return told.find(([, { eventType }]) => eventType === "web_app_request_file_download")?.[1].eventData.url ?? null;
      });
    await expect.poll(offered).not.toBeNull();
    const start = await page.evaluate(async (url) => (await (await fetch(url)).text()).slice(0, 5), (await offered()) ?? "");
    expect(start).toBe("%PDF-");
  });

  test("no other site can show the panel in a frame", async ({ browser, baseURL }) => {
    const page = await browser.newPage(); // the refusal is a console error, which every other test forbids
    const refusal = page.waitForEvent("console", { predicate: (message) => message.text().includes("frame-ancestors") });
    await showInFrame(page, "https://web.telegram.org.example.uz", `${baseURL ?? ""}/`);
    await refusal;
    expect(await page.frames()[1]?.locator("#root").count()).toBe(0);
    await page.close();
  });
});
