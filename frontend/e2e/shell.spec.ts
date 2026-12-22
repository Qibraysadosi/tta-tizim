/** Sign-in, navigation, roles, filters, theme and session of the panel, on a phone and on a computer. */
import { expect, type Page, test as base } from "@playwright/test";
import { MockApi, PASSWORD } from "./support/mock-api";

/** Every test also fails on a console error, on a violation of the content policy and on a call to another site. */
const test = base.extend<{ strict: undefined }>({
  strict: [
    async ({ page, baseURL }, use) => {
      const problems: string[] = [];
      page.on("pageerror", (error) => problems.push(error.message));
      page.on("console", (message) => {
        // The browser itself reports every refused call; refusals are a normal part of these tests.
        const isRefusal = message.text().startsWith("Failed to load resource");
        if (message.type() === "error" && !isRefusal) problems.push(message.text());
      });
      page.on("request", (request) => {
        const url = request.url();
        if (!url.startsWith(baseURL ?? "") && !/^(data|blob):/.test(url)) problems.push(`external request: ${url}`);
      });
      await use(undefined);
      expect(problems).toEqual([]);
    },
    { auto: true },
  ],
});

const isPhone = () => test.info().project.name === "phone";

const title = (page: Page, name: string) => expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
const menu = (page: Page) => page.getByRole("navigation", { name: "Asosiy menyu" });
const params = (page: Page) => new URL(page.url()).searchParams;

async function signIn(page: Page, password = PASSWORD) {
  await page.getByLabel("Login").fill("botir");
  await page.getByLabel("Parol", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Kirish" }).click();
}

const openProfile = (page: Page) => page.getByRole("button", { name: "Profil: Namunaev Botir" }).click();

/** Controls inside `where` that a thumb would miss: less than 44 px in one direction. */
const tooSmall = (page: Page, where: string) =>
  page.evaluate(
    (selector) =>
      [...document.querySelectorAll(selector)]
        .flatMap((area) => [...area.querySelectorAll("a, button, label:has(input)")])
        .map((element) => ({ text: element.textContent || element.ariaLabel, box: element.getBoundingClientRect() }))
        // While a sheet opens, Chrome measures 43.99997 for 44
        .filter(({ box }) => box.width > 0 && Math.min(box.height, box.width) < 43.99)
        .map(({ text, box }) => `${text ?? ""} ${Math.round(box.width)}x${Math.round(box.height)}`),
    where,
  );

test.describe("the first seconds", () => {
  test("before the code arrives, the mark stands there in the brightness of Telegram", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "light" });
    let arrive = () => {};
    const slow = new Promise<void>((resolve) => (arrive = resolve));
    await page.route(/\/assets\/index-.*\.js/, async (route) => {
      await slow;
      await route.continue();
    });
    await MockApi.install(page);
    const night = JSON.stringify({ bg_color: "#17212b", text_color: "#f5f5f5", button_color: "#5288c1" });
    await page.goto(`/#tgWebAppThemeParams=${encodeURIComponent(night)}`, { waitUntil: "commit" });

    const mark = page.locator("#root svg");
    await expect(mark).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    expect(await mark.boundingBox()).toMatchObject({ width: 40, height: 40 });
    arrive();
    await title(page, "Panelga kirish");
    await expect(page.locator("html")).toHaveAttribute("data-telegram", "");
  });

  test("a server that accepts the call but stays silent is not waited for without end", async ({ page }) => {
    await page.clock.install();
    const api = await MockApi.install(page, { hasSession: true, isSilent: true });
    await page.goto("/");
    await expect.poll(() => api.count("POST /api/auth/refresh")).toBe(1);
    await page.clock.runFor(29_000);
    await expect(page.getByRole("status")).toHaveText("Panel ochilmoqda");
    await page.clock.runFor(1_000);
    await expect(page.getByRole("alert")).toContainText("Server juda uzoq javob bermadi.");

    api.isSilent = false;
    await page.getByRole("button", { name: "Qayta urinish" }).click();
    await title(page, "Bosh sahifa");
  });
});

test.describe("sign-in", () => {
  test("leads to the requested page, and signing out closes it again", async ({ page }) => {
    await MockApi.install(page);
    await page.goto("/operatorlar?period=today");
    await title(page, "Panelga kirish");
    await expect(page).toHaveURL("/kirish");

    await signIn(page);
    await title(page, "Operatorlar");
    await expect(page).toHaveURL("/operatorlar?period=today");
    await expect(page).toHaveTitle("Operatorlar | TTA nazorat paneli");

    await menu(page).getByRole("link", { name: "Lidlar" }).click();
    await title(page, "Lidlar");
    await openProfile(page);
    await page.getByRole("button", { name: "Chiqish" }).click();
    await title(page, "Panelga kirish");
    await page.goBack();
    await title(page, "Panelga kirish");
  });

  test("explains a wrong password and lets the user look at it", async ({ page }) => {
    await MockApi.install(page);
    await page.goto("/");
    await signIn(page, "xato-parol");
    await expect(page.getByRole("alert")).toHaveText("Login yoki parol noto'g'ri.");
    await expect(page.getByLabel("Login")).toHaveValue("botir");
    // Somebody at a keyboard goes on from the button, not from the start of the page.
    await expect(page.getByRole("button", { name: "Kirish" })).toBeFocused();

    const password = page.getByLabel("Parol", { exact: true });
    await expect(password).toHaveAttribute("type", "password");
    await page.getByRole("button", { name: "Parolni ko'rsatish" }).click();
    await expect(password).toHaveAttribute("type", "text");
    await expect(password).toHaveValue("xato-parol");
  });

  test("counts down after too many attempts and then opens again", async ({ page }) => {
    await page.clock.install();
    const api = await MockApi.install(page);
    api.blockedFor = 90;
    await page.goto("/");
    await signIn(page);
    await expect(page.getByRole("alert")).toContainText("Juda ko'p urinish bo'ldi.");
    await expect(page.getByRole("button", { name: "1 daqiqa 30 soniya kuting" })).toBeDisabled();

    await page.clock.runFor(31_000);
    await expect(page.getByRole("button", { name: /^5\d soniya kuting$/ })).toBeDisabled();
    await page.clock.fastForward(60_000);
    api.blockedFor = 0;
    await page.getByRole("button", { name: "Kirish" }).click();
    await title(page, "Bosh sahifa");
  });
});

test.describe("navigation", () => {
  test("opens every page of the menu", async ({ page }) => {
    await MockApi.install(page, { hasSession: true, role: "admin" });
    await page.goto("/");
    await title(page, "Bosh sahifa");

    const everyday = ["Lidlar", "Operatorlar", "Voronka", "Bosh sahifa"];
    for (const name of everyday) {
      await menu(page).getByRole("link", { name }).click();
      await title(page, name);
      await expect(menu(page).getByRole("link", { name })).toHaveAttribute("aria-current", "page");
      // The keyboard and the screen reader go on from the new page.
      await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
    }

    const others = ["Vaucher solishtirish", "Guruhlar va davomat", "Tabel", "Reklama", "Hisobotlar", "Import", "Sozlamalar"];
    for (const name of others) {
      if (isPhone()) await menu(page).getByRole("button", { name: "Yana" }).click();
      await page.getByRole("link", { name }).click();
      await title(page, name);
      await expect(page.getByRole("dialog")).toHaveCount(0);
    }
  });

  test("an unknown address gets a page with a way home", async ({ page }) => {
    await MockApi.install(page, { hasSession: true });
    await page.goto("/yoq-sahifa");
    await title(page, "Sahifa topilmadi");
    await page.getByRole("link", { name: "Bosh sahifaga qaytish" }).click();
    await title(page, "Bosh sahifa");
  });

  test("a page whose code is gone after an update keeps the menu and offers to reload", async ({ page }) => {
    await MockApi.install(page, { hasSession: true });
    await page.goto("/");
    await title(page, "Bosh sahifa");
    await page.route(/\/assets\/FunnelPage-.*\.js/, (route) => route.fulfill({ status: 404, body: "" }));

    await menu(page).getByRole("link", { name: "Voronka" }).click();
    await title(page, "Sahifa ochilmadi");
    await expect(page.getByRole("button", { name: "Qayta yuklash" })).toBeVisible();
    await menu(page).getByRole("link", { name: "Lidlar" }).click();
    await title(page, "Lidlar");

    await menu(page).getByRole("link", { name: "Voronka" }).click();
    await title(page, "Sahifa ochilmadi");
    await page.unroute(/\/assets\/FunnelPage-.*\.js/);
    await page.getByRole("button", { name: "Qayta yuklash" }).click();
    await title(page, "Voronka");
  });

  test("an operator sees three pages and a friendly refusal on the others", async ({ page }) => {
    await MockApi.install(page, { hasSession: true, role: "operator" });
    await page.goto("/");
    await title(page, "Bosh sahifa");
    await expect(menu(page).getByRole("link")).toHaveText(["Bosh sahifa", "Lidlar", "Operatorlar"]);
    await expect(menu(page).getByRole("button", { name: "Yana" })).toHaveCount(0);

    await page.goto("/vaucher");
    await title(page, "Bu sahifaga ruxsat yo'q");
    await expect(page.getByText("Sahifa «Operator» roli uchun yopiq.")).toBeVisible();
  });
});

test("filters live in the address and go along to other pages", async ({ page }) => {
  await MockApi.install(page, { hasSession: true });
  await page.goto("/");

  if (isPhone()) {
    await page.getByRole("button", { name: "Filtr", exact: true }).click();
    const sheet = page.getByRole("dialog", { name: "Filtrlar" });
    await sheet.getByRole("button", { name: "30 kun" }).click();
    await sheet.getByRole("button", { name: "Kurs" }).click();
    await sheet.getByRole("checkbox", { name: "Massaj" }).check();
    await sheet.getByRole("checkbox", { name: "Tanilmagan kurs" }).check();
    await sheet.getByRole("button", { name: "Tuman" }).click();
    // The options unfold in sight, and the list that was open before makes room.
    await expect(sheet.getByRole("checkbox", { name: "Chilonzor" })).toBeInViewport();
    await expect(sheet.getByRole("group", { name: "Kurs" })).toHaveCount(0);
    await sheet.getByRole("searchbox", { name: "Tuman qidirish" }).fill("ulugbek");
    await sheet.getByRole("checkbox", { name: "Mirzo Ulug'bek" }).check();
    expect(params(page).size).toBe(0); // nothing is applied before the button
    await sheet.getByRole("button", { name: "Ko'rsatish" }).click();
    await expect(sheet).toBeHidden();
    await expect(page.getByRole("button", { name: "Filtr, 2 ta tanlangan" })).toBeVisible();
  } else {
    await page.getByRole("button", { name: /^7 kun/ }).click();
    await page.getByRole("dialog", { name: "Davr" }).getByRole("button", { name: "30 kun" }).click();
    await page.getByRole("button", { name: "Kurs" }).click();
    await page.getByRole("checkbox", { name: "Massaj" }).check();
    await page.getByRole("checkbox", { name: "Tanilmagan kurs" }).check();
    await page.getByRole("button", { name: "Tuman" }).click();
    await page.getByRole("searchbox", { name: "Tuman qidirish" }).fill("ulugbek");
    await page.getByRole("checkbox", { name: "Mirzo Ulug'bek" }).check();
    // A click on a heading takes the focus from the check box, but Esc still closes the drop-down.
    await page.getByRole("dialog", { name: "Tuman" }).getByText("Toshkent shahri").click();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("button", { name: "Kurs: 2 ta" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Tuman: Mirzo Ulug'bek" })).toBeFocused();
  }
  await expect(page).toHaveURL("/?period=30d&course_id=0&course_id=5&district_id=3");

  await menu(page).getByRole("link", { name: "Lidlar" }).click();
  await title(page, "Lidlar");
  await expect(page).toHaveURL("/lidlar?period=30d&course_id=0&course_id=5&district_id=3");
  await page.reload();
  await expect(page.getByRole("button", { name: isPhone() ? "«Massaj» filtrini olib tashlash" : "Kurs: 2 ta" })).toBeVisible();

  if (isPhone()) {
    await page.getByRole("button", { name: "«Massaj» filtrini olib tashlash" }).click();
    await expect(page).toHaveURL("/lidlar?period=30d&course_id=0&district_id=3");
  } else {
    await page.getByRole("button", { name: "Tozalash" }).click();
    await expect(page).toHaveURL("/lidlar?period=30d");
  }
});

test("a custom period is chosen by two dates", async ({ page }) => {
  await MockApi.install(page, { hasSession: true });
  await page.goto("/lidlar");
  await page.getByRole("button", { name: /^7 kun/ }).click();
  await page.getByRole("button", { name: "Boshqa davr" }).click();
  await page.getByLabel("Boshlanishi").fill("2026-11-05");
  await page.getByLabel("Tugashi").fill("2026-11-20");
  if (isPhone()) await page.getByRole("button", { name: "Ko'rsatish" }).click();
  await expect(page).toHaveURL("/lidlar?period=custom&from=2026-11-05&to=2026-11-20");
});

test("the chosen theme is applied at once and survives a reload", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await MockApi.install(page, { hasSession: true });
  await page.goto("/");
  const html = page.locator("html");
  await expect(html).toHaveAttribute("data-theme", "light");
  const background = () => html.evaluate((element) => getComputedStyle(element).backgroundColor);
  const light = await background();

  await openProfile(page);
  await page.getByText("Qorong'i").click();
  await expect(html).toHaveAttribute("data-theme", "dark");
  expect(await background()).not.toBe(light);

  await page.reload();
  await title(page, "Bosh sahifa");
  await expect(html).toHaveAttribute("data-theme", "dark");

  await openProfile(page);
  await page.getByText("Avtomatik").click();
  await expect(html).toHaveAttribute("data-theme", "light");
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(html).toHaveAttribute("data-theme", "dark");
});

test.describe("session", () => {
  test("an expired token is renewed without the user noticing", async ({ page }) => {
    const api = await MockApi.install(page, { hasSession: true });
    await page.goto("/import"); // a page that asks for nothing but the session
    await title(page, "Bu sahifaga ruxsat yo'q");
    api.validToken = 99;
    api.calls.length = 0;

    await menu(page).getByRole("link", { name: "Lidlar" }).click();
    await title(page, "Lidlar");
    await expect.poll(() => api.count("GET /api/meta")).toBe(2);
    expect(api.count("POST /api/auth/refresh")).toBe(1);
  });

  test("when it cannot be renewed, the user signs in again and returns", async ({ page }) => {
    const api = await MockApi.install(page, { hasSession: true });
    await page.goto("/import");
    await title(page, "Bu sahifaga ruxsat yo'q");
    api.validToken = 99;
    api.hasSession = false;

    await menu(page).getByRole("link", { name: "Lidlar" }).click();
    await title(page, "Panelga kirish");
    await expect(page.getByText("Sessiya muddati tugadi. Qaytadan kiring.")).toBeVisible();
    await signIn(page);
    await title(page, "Lidlar");
  });

  test("the password is changed in the profile", async ({ page }) => {
    const api = await MockApi.install(page, { hasSession: true });
    await page.goto("/");
    await openProfile(page);
    await page.getByRole("button", { name: "Parolni almashtirish" }).click();
    const dialog = page.getByRole("dialog", { name: "Parolni almashtirish" });
    await expect(dialog.getByLabel("Hozirgi parol")).toBeFocused();

    await dialog.getByLabel("Hozirgi parol").fill("xato-parol");
    await dialog.getByLabel("Yangi parol", { exact: true }).fill("yangi-namuna-parol");
    await dialog.getByLabel("Yangi parolni takrorlang").fill("yangi-namuna");
    await dialog.getByRole("button", { name: "Parolni saqlash" }).click();
    await expect(dialog.getByText("Parollar bir xil emas.")).toBeVisible();
    expect(api.count("POST /api/auth/password")).toBe(0);

    await dialog.getByLabel("Yangi parolni takrorlang").fill("yangi-namuna-parol");
    await dialog.getByRole("button", { name: "Parolni saqlash" }).click();
    await expect(dialog.getByRole("alert")).toHaveText("Hozirgi parol noto'g'ri.");

    await dialog.getByLabel("Hozirgi parol").fill(PASSWORD);
    await dialog.getByRole("button", { name: "Parolni saqlash" }).click();
    await expect(dialog).toBeHidden();
    await expect(page.getByText("Parol almashtirildi.")).toBeVisible();
    expect(api.count("POST /api/auth/refresh")).toBe(2); // at the start and after the change
  });
});

test("a dialog keeps the keyboard inside, closes on Esc and gives the focus back", async ({ page }) => {
  test.skip(!isPhone(), "the wide layout has drop-downs instead");
  await MockApi.install(page, { hasSession: true });
  await page.goto("/");
  const opener = page.getByRole("button", { name: "Filtr", exact: true });
  await opener.focus();
  await page.keyboard.press("Enter");
  const sheet = page.getByRole("dialog", { name: "Filtrlar" });
  await expect(sheet).toBeVisible();

  for (let press = 0; press < 30; press += 1) {
    await page.keyboard.press("Tab");
    // Between the last and the first control the focus passes the browser's own bar: nothing on the page has it then.
    const isOutside = await page.evaluate(
      () => document.activeElement !== document.body && !document.activeElement?.closest("dialog"),
    );
    expect(isOutside).toBe(false);
  }
  await page.keyboard.press("Escape");
  await expect(sheet).toBeHidden();
  await expect(opener).toBeFocused();
});

test("a window opened on a tablet stays usable when the tablet is turned", async ({ page }) => {
  test.skip(isPhone(), "a phone keeps its layout");
  await page.setViewportSize({ width: 820, height: 1180 });
  await MockApi.install(page, { hasSession: true });
  await page.goto("/");
  await menu(page).getByRole("button", { name: "Yana" }).click();
  const more = page.getByRole("dialog", { name: "Boshqa sahifalar" });
  await expect(more).toBeVisible();
  await page.setViewportSize({ width: 1180, height: 820 });
  await more.getByRole("button", { name: "Yopish" }).click();
  await expect(more).toBeHidden();
  await menu(page).getByRole("link", { name: "Lidlar" }).click();
  await title(page, "Lidlar");
});

test("on a narrow phone everything fits and is large enough for a thumb", async ({ page }) => {
  test.skip(!isPhone());
  await page.setViewportSize({ width: 360, height: 640 });
  await MockApi.install(page, { hasSession: true, role: "admin" });
  await page.goto("/?course_id=1&course_id=2&district_id=3&operator_id=0");
  await expect(page.getByRole("button", { name: "«Buxgalteriya» filtrini olib tashlash" })).toBeVisible();

  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(360);
  expect(await tooSmall(page, "nav, header, main")).toEqual([]);
  await openProfile(page);
  await expect(page.getByText("Qorong'i")).toBeVisible();
  expect(await tooSmall(page, "dialog[open]")).toEqual([]);
});

test("the keyboard can skip the menu", async ({ page }) => {
  test.skip(isPhone(), "phones have no Tab key");
  await MockApi.install(page, { hasSession: true });
  await page.goto("/");
  await title(page, "Bosh sahifa");
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Asosiy qismga o'tish" });
  await expect(skip).toBeFocused();
  await expect(skip).toBeInViewport();
  await page.keyboard.press("Enter");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: /^7 kun/ })).toBeFocused();
});
