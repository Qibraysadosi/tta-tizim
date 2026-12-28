/** Page «Sozlamalar» and its sub-pages against the real backend. Every test puts back what it has changed. */
import type { Page } from "@playwright/test";
import { type DemoApi, expect, isPhone, signIn, test } from "../support/demo";
import { saveScreenshot } from "../support/screenshot";

const seed = `${Date.now() % 1_000_000}`;

interface Unknown {
  total: number;
  items: { key: string; text: string; count: number }[];
}

interface Course {
  id: number;
  name: string;
  aliases: string[];
  is_active: boolean;
}

/** The figures are computed again in the background; until then every page shows the old ones. */
const recalculated = (api: DemoApi) =>
  expect
    .poll(async () => (await api.get<{ status: string }>("/api/settings/recalculation")).status, { timeout: 60_000 })
    .toBe("idle");

const toast = (page: Page, text: string | RegExp) => page.getByRole("status").getByText(text);

test("the list leads to every page, and counts what waits to be assigned", async ({ page }) => {
  const api = await signIn(page, "admin");
  await page.goto("/sozlamalar");
  const unknown = await api.get<Record<"courses" | "districts" | "operators", Unknown>>("/api/settings/unrecognized?limit=1");
  const total = unknown.courses.total + unknown.districts.total + unknown.operators.total;
  if (total > 0) await expect(page.getByRole("link", { name: /^Tanilmaganlar/ })).toContainText(`${total} ta`);

  const names = [
    "Tanilmaganlar",
    "Kurslar",
    "Tumanlar",
    "Operatorlar",
    "Markaz nomlari",
    "Kartochka so'zlari",
    "Reaksiyalar",
    "Solishtirish qoidalari",
    "Ish vaqti va qarovsizlik",
    "Imtihon va ma'lumot eskirishi",
    "Tabel imzolovchilari",
    "Foydalanuvchilar",
    "API tokenlar",
    "Amallar tarixi",
  ];
  const main = page.getByRole("main");
  await expect(main.getByRole("link")).toHaveCount(names.length);
  for (const name of names) {
    await main.getByRole("link", { name: new RegExp(`^${name}`) }).click();
    await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
    // Its content has come, whether the list is empty (no token yet) or not: no skeleton and no error.
    await expect(main.locator("section").first()).toBeVisible();
    await expect(main.getByText("Yuklanmoqda")).toHaveCount(0);
    await expect(main.getByRole("alert")).toHaveCount(0);
    await page.goBack();
    await expect(page.getByRole("heading", { level: 1, name: "Sozlamalar" })).toBeVisible();
  }
});

test("an unknown text becomes a spelling of a course with one choice, and can be taken away again", async ({ page }) => {
  const api = await signIn(page, "admin");
  const { courses } = await api.get<{ courses: Unknown }>("/api/settings/unrecognized?limit=100");
  const [unknown] = courses.items;
  test.skip(!unknown, "no unknown course in the demo data");
  if (!unknown) return;
  const [course] = (await api.get<Course[]>("/api/settings/courses")).filter(({ is_active }) => is_active);
  if (!course) throw new Error("the demo data have no course");

  await page.goto("/sozlamalar/tanilmaganlar");
  await page.getByRole("link", { name: `«${unknown.text}»` }).click();
  const picker = page.getByRole("dialog", { name: `«${unknown.text}»` });
  await picker.getByRole("button", { name: course.name, exact: true }).click();
  await expect(toast(page, `«${unknown.text}» endi «${course.name}» deb taniladi.`)).toBeVisible({ timeout: 20_000 });
  await expect(picker).toBeHidden();
  await expect(page.getByRole("link", { name: `«${unknown.text}»` })).toBeHidden();
  const after = await api.get<Course[]>("/api/settings/courses");
  expect(after.find(({ id }) => id === course.id)?.aliases).toContain(unknown.text);
  await recalculated(api);

  // The way back: the spelling leaves the list of the course.
  await page.goto(`/sozlamalar/kurslar?id=${course.id}`);
  const form = page.getByRole("dialog", { name: course.name });
  await expect(form.getByLabel("Kurs nomi")).toHaveValue(course.name);
  const more = form.getByRole("button", { name: /^yana \d+ ta$/ });
  if (await more.isVisible()) await more.click();
  await form.getByRole("button", { name: `«${unknown.text}» yozuvini olib tashlash` }).click();
  await form.getByRole("button", { name: "Saqlash" }).click();
  await expect(toast(page, `«${course.name}» saqlandi.`)).toBeVisible({ timeout: 20_000 });
  await expect(form).toBeHidden();
  await recalculated(api);
  const restored = await api.get<{ courses: Unknown }>("/api/settings/unrecognized?limit=100");
  expect(restored.courses.items.map(({ text }) => text)).toContain(unknown.text);
});

test("a course: a taken spelling is explained, back closes the window, unsaved text is not lost", async ({ page }) => {
  const api = await signIn(page, "admin");
  const [taken] = await api.get<Course[]>("/api/settings/courses");
  if (!taken) throw new Error("the demo data have no course");
  await page.goto("/sozlamalar/kurslar");
  await page.getByRole("button", { name: "Kurs qo'shish" }).click();
  const form = page.getByRole("dialog", { name: "Yangi kurs" });
  await form.getByRole("button", { name: "Saqlash" }).click();
  await expect(form.getByText("Nomini yozing.")).toBeVisible();

  const name = `Sinov kursi ${seed}`;
  await form.getByLabel("Kurs nomi").fill(name);
  await form.getByRole("textbox", { name: "Boshqa yozilishlari" }).fill(taken.name);
  await form.getByRole("button", { name: "Saqlash" }).click();
  await expect(form.getByRole("alert")).toHaveText(new RegExp(`yozuvi allaqachon «${taken.name}» nomiga tegishli`));
  const cross = form.getByRole("button", { name: /yozuvini olib tashlash$/ });
  // Large enough for a thumb
  if (isPhone()) expect((await cross.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  await cross.click();

  await page.goBack();
  const question = page.getByRole("dialog", { name: "O'zgarishlar saqlanmagan" });
  await question.getByRole("button", { name: "Davom etish" }).click();
  await expect(form.getByLabel("Kurs nomi")).toHaveValue(name);
  await form.getByRole("button", { name: "Saqlash" }).click();
  await expect(toast(page, `«${name}» saqlandi.`)).toBeVisible({ timeout: 20_000 });
  await expect(page).toHaveURL(/\/sozlamalar\/kurslar$/);

  // Nothing is ever deleted: a course that is not needed is switched off, and stays in the list as such.
  const row = isPhone() ? page.getByRole("listitem").filter({ hasText: name }) : page.getByRole("row").filter({ hasText: name });
  await row.getByRole("link").click();
  const edit = page.getByRole("dialog", { name });
  await edit.getByRole("switch", { name: "Kurs ochiq" }).uncheck();
  await edit.getByRole("button", { name: "Saqlash" }).click();
  await expect(edit).toBeHidden({ timeout: 20_000 });
  await expect(row.getByText("Faol emas")).toBeVisible();
  await page.reload();
  await expect(row).toBeVisible();
  await recalculated(api);
});

test("220 districts are found by a spelling or by region", async ({ page }) => {
  await signIn(page, "admin");
  await page.goto("/sozlamalar/tumanlar");
  const rows = isPhone()
    ? page.getByRole("list", { name: "Tumanlar" }).getByRole("listitem")
    : page.getByRole("table", { name: "Tumanlar" }).locator("tbody tr").filter({ has: page.getByRole("link") });
  await expect(rows.first()).toBeVisible();
  const all = await rows.count();
  expect(all).toBeGreaterThan(200);
  await page.getByRole("searchbox", { name: "Tuman yoki yozilishi" }).fill("ulugbek");
  await expect(rows.first()).toContainText("Mirzo Ulug'bek");
  expect(await rows.count()).toBeLessThan(10);
  await page.getByRole("searchbox", { name: "Tuman yoki yozilishi" }).fill("");
  await page.getByRole("combobox", { name: "Hudud" }).selectOption("Xorazm viloyati");
  await expect(rows.filter({ hasText: "Urganch" }).first()).toBeVisible();
  expect(await rows.count()).toBeLessThan(20);
});

test("a matching rule changes the answers of all pages; leaving without saving asks", async ({ page }) => {
  test.slow();
  const api = await signIn(page, "admin");
  const count = async () =>
    (await api.get<{ counts: { found: number } }>("/api/matching?subject=leads&page=1&page_size=1")).counts.found;
  const settings = await api.get<{ matching: { q3_only_incomplete: boolean } }>("/api/settings");
  expect(settings.matching.q3_only_incomplete).toBe(false);
  const before = await count();

  await page.goto("/sozlamalar/solishtirish");
  const narrow = page.getByLabel("Faqat ismi to'liq bo'lmagan lidlarga");
  await narrow.check();
  await page.getByRole("link", { name: "Orqaga" }).click();
  await page.getByRole("dialog", { name: "O'zgarishlar saqlanmagan" }).getByRole("button", { name: "Davom etish" }).click();
  await page.getByRole("button", { name: "Saqlash" }).click();
  await expect(toast(page, "Saqlandi.")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("Saqlanmagan o'zgarishlar bor")).toBeHidden();
  await recalculated(api);
  // The rule for full names is off now, so fewer leads are found.
  expect(await count()).toBeLessThan(before);

  await page.getByLabel("Hamma lidlarga").check();
  await page.getByRole("button", { name: "Saqlash" }).click();
  await recalculated(api);
  await expect.poll(count, { timeout: 60_000 }).toBe(before);
});

test("a value that does not fit is explained beside its field and changes nothing", async ({ page }) => {
  const api = await signIn(page, "admin");
  const before = await api.get<{ exam: Record<string, unknown>; work: { days: number[] } }>("/api/settings");

  await page.goto("/sozlamalar/imtihon");
  const hours = page.getByLabel("Kamida necha soat qatnashish kerak");
  await expect(hours).not.toHaveValue("");
  const saved = await hours.inputValue();
  await hours.fill("0");
  await page.getByRole("button", { name: "Saqlash" }).click();
  await expect(page.getByText("0 dan katta bo'lsin.")).toBeVisible();
  await page.getByRole("button", { name: "Bekor qilish" }).click();
  await expect(hours).toHaveValue(saved);

  await page.goto("/sozlamalar/ish-vaqti");
  const days = page.getByRole("group", { name: "Ish kunlari" }).getByRole("button", { pressed: true });
  await expect(days).toHaveCount(before.work.days.length);
  for (let left = before.work.days.length; left > 0; left -= 1) await days.first().click();
  await page.getByRole("button", { name: "Saqlash" }).click();
  await expect(page.getByText("Kamida bitta ish kunini tanlang.")).toBeVisible();

  const after = await api.get<typeof before>("/api/settings");
  expect([after.exam, after.work]).toEqual([before.exam, before.work]);
});

test("a new account gets a password that is shown once and works", async ({ page, browser, baseURL }) => {
  const api = await signIn(page, "admin");
  await page.goto("/sozlamalar/foydalanuvchilar");
  await page.getByRole("button", { name: "Qo'shish" }).click();
  const form = page.getByRole("dialog", { name: "Yangi foydalanuvchi" });
  await form.getByLabel("Ism-familiyasi").fill("Sinova Namuna");
  await form.getByLabel("Login").fill(`Sinov.${seed}`);
  await form.getByRole("button", { name: "Saqlash" }).click();
  await expect(form.getByText("Operator roli uchun qaysi operator ekanini tanlang.")).toBeVisible();
  await form.getByLabel("Rahbar", { exact: true }).check();
  await form.getByRole("button", { name: "Saqlash" }).click();

  await expect(form.getByRole("heading", { name: "Parolni hozir yuboring" })).toBeVisible({ timeout: 20_000 });
  const password = await form.locator("dd").nth(1).innerText();
  expect(password).toMatch(/^[a-z2-9]{4}-[a-z2-9]{4}-[a-z2-9]{4}$/);
  // A tap beside the window must not throw the password away.
  await page.mouse.click(5, 5);
  await page.getByRole("dialog", { name: "Parolni yozib oldingizmi?" }).getByRole("button", { name: "Qaytish" }).click();
  // Once it is copied, nobody is asked any more.
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await form.getByRole("button", { name: "Nusxalash" }).click();
  await expect(form.getByRole("button", { name: "Nusxalandi" })).toBeVisible();
  await form.getByRole("button", { name: "Tushunarli" }).click();
  await expect(form).toBeHidden();

  // The account opens the panel with this password, in lower case or not.
  const visitor = await browser.newContext({ baseURL });
  const other = await visitor.newPage();
  await other.goto("/kirish");
  await other.getByLabel("Login").fill(`sinov.${seed}`);
  await other.getByLabel("Parol", { exact: true }).fill(password);
  await other.getByRole("button", { name: "Kirish" }).click();
  await expect(other.getByRole("heading", { level: 1, name: "Bosh sahifa" })).toBeVisible({ timeout: 20_000 });

  // Blocked, it is thrown out at once.
  const accounts = await api.get<{ id: number; login: string }[]>("/api/users");
  const id = accounts.find(({ login }) => login === `sinov.${seed}`)?.id;
  await page.goto(`/sozlamalar/foydalanuvchilar?id=${id ?? 0}`);
  const edit = page.getByRole("dialog", { name: "Sinova Namuna" });
  await edit.getByRole("switch", { name: "Panelga kira oladi" }).uncheck();
  await edit.getByRole("button", { name: "Saqlash" }).click();
  await expect(edit).toBeHidden({ timeout: 20_000 });
  await other.goto("/lidlar");
  await expect(other.getByRole("button", { name: "Kirish" })).toBeVisible({ timeout: 20_000 });
  await visitor.close();

  // The trail tells who did it, in words.
  await page.goto("/sozlamalar/tarix");
  await expect(page.getByText(`Foydalanuvchini o'zgartirdi: sinov.${seed} (kirish ruxsati)`)).toBeVisible();
  await expect(page.getByText(`Foydalanuvchi qo'shdi: sinov.${seed}, rahbar`)).toBeVisible();
});

test("signing out everywhere closes the panel on the other device, too", async ({ page, browser, baseURL }) => {
  await signIn(page, "admin");
  const second = await browser.newContext({ baseURL });
  const other = await second.newPage();
  await signIn(other, "admin");
  await other.goto("/sozlamalar");
  await expect(other.getByRole("heading", { level: 1, name: "Sozlamalar" })).toBeVisible();

  await page.goto("/sozlamalar/foydalanuvchilar");
  await page.getByRole("button", { name: "Hammasidan chiqish" }).click();
  for (const screen of [page, other]) {
    if (screen === other) await other.reload();
    await expect(screen.getByRole("button", { name: "Kirish" })).toBeVisible({ timeout: 20_000 });
  }
  await second.close();
});

test("a token for a bot is shown once, opens the ingest API and is dead as soon as it is stopped", async ({ page }) => {
  const api = await signIn(page, "admin");
  await page.goto("/sozlamalar/tokenlar");
  await page.getByRole("button", { name: "Token yaratish" }).click();
  const form = page.getByRole("dialog", { name: "Yangi token" });
  const name = `Sinov boti ${seed}`;
  await form.getByLabel("Kim uchun").fill(name);
  await form.getByRole("button", { name: "Yaratish" }).click();
  await expect(form.getByRole("heading", { name: "Tokenni hozir nusxalang" })).toBeVisible({ timeout: 20_000 });
  const token = await form.locator("dd").innerText();
  expect(token).toMatch(/^tta_[\w-]{40,}$/);
  // Nothing was copied: the main button would throw the token away, so it asks.
  await form.getByRole("button", { name: "Tushunarli" }).click();
  const isTaken = page.getByRole("dialog", { name: "Tokenni nusxalab oldingizmi?" });
  await isTaken.getByRole("button", { name: "Yopish" }).last().click();
  await expect(form).toBeHidden();
  // Only its first characters can be seen from now on.
  await expect(page.getByText(`${token.slice(0, 12)}…`)).toBeVisible();
  await expect(page.getByText(token)).toBeHidden();
  const saved = (await api.get<{ name: string; scopes: string[] }[]>("/api/tokens")).find((one) => one.name === name);
  expect(saved?.scopes).toEqual(["ingest:leads"]);

  // An empty body: the token is accepted and the body is refused, so nothing is stored.
  const knock = async () =>
    (await page.request.post("/api/ingest/leads", { headers: { Authorization: `Bearer ${token}` }, data: {} })).status();
  expect(await knock()).toBe(422);
  await page.getByRole("button", { name: `«${name}» tokenini to'xtatish` }).click();
  const question = page.getByRole("dialog", { name: `«${name}» tokeni to'xtatilsinmi?` });
  await question.getByRole("button", { name: "To'xtatish" }).click();
  await expect(toast(page, `«${name}» tokeni to'xtatildi.`)).toBeVisible({ timeout: 20_000 });
  await expect(question).toBeHidden();
  await expect(page).toHaveURL(/\/sozlamalar\/tokenlar$/);
  expect(await knock()).toBe(401);

  await page.goto("/sozlamalar/tarix");
  await expect(page.getByText(`API tokenni to'xtatdi: ${name}`)).toBeVisible();
});

test("nobody but an administrator gets in", async ({ page }) => {
  await signIn(page, "rahbar");
  for (const path of ["/sozlamalar", "/sozlamalar/kurslar", "/sozlamalar/foydalanuvchilar", "/sozlamalar/tokenlar"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: "Bu sahifaga ruxsat yo'q" })).toBeVisible();
  }
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  // No picture of a new password or token, not even of its first characters: the repository may be public.
  const PICTURES = [
    ["12-sozlamalar", "/sozlamalar", /^\d+ ta$/],
    ["12-sozlamalar-tanilmaganlar", "/sozlamalar/tanilmaganlar", /marta uchragan/],
    ["12-sozlamalar-kurs", "/sozlamalar/kurslar?id=2", "Kurs ochiq"],
    ["12-sozlamalar-reaksiyalar", "/sozlamalar/reaksiyalar", "Yangi reaksiya"],
    ["12-sozlamalar-solishtirish", "/sozlamalar/solishtirish", "3. Shu kursda shu ismli odam"],
    ["12-sozlamalar-ish-vaqti", "/sozlamalar/ish-vaqti", "Qarovsiz lid"],
    ["12-sozlamalar-foydalanuvchilar", "/sozlamalar/foydalanuvchilar", "Demo rahbar"],
    ["12-sozlamalar-token", "/sozlamalar/tokenlar?id=new", "Nima yubora oladi"],
  ] as const;

  test("12 sozlamalar", async ({ page }) => {
    await signIn(page, "admin");
    for (const [name, path, text] of PICTURES) {
      await page.goto(path);
      await expect(page.getByText(text).first()).toBeAttached();
      // A window that was opened by its address shows the ring of the keyboard on its first button.
      await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
      await saveScreenshot(page, name);
    }
    if (!isPhone()) return;
    await page.emulateMedia({ colorScheme: "dark" });
    await page.goto("/sozlamalar");
    await expect(page.getByText(/^\d+ ta$/)).toBeVisible();
    await saveScreenshot(page, "12-sozlamalar-qorongi");
  });

  // The demo data know everybody. On the first day nobody is known: here some of its operators still wait.
  test("12 sozlamalar, bu kim", async ({ page }) => {
    const api = await signIn(page, "admin");
    const waiting = ["Malika Call", "Nodira", "Sardor", "Zarina"];
    const { last_day: lastDay } = await api.get<{ last_day: string }>("/api/meta");
    const unknown = await api.get<Record<string, Unknown>>("/api/settings/unrecognized?limit=100");
    const operators = await api.get<{ display_name: string }[]>("/api/settings/operators");
    const people = waiting.map((text, index) => ({ key: `${index}`, text, count: 412 - 57 * index, last_day: lastDay }));
    const answers: Record<string, unknown> = {
      "/api/settings/unrecognized": { ...unknown, operators: { total: people.length, items: people } },
      "/api/settings/operators": operators.filter(({ display_name: name }) => !waiting.includes(name)),
    };
    await page.route(
      ({ pathname }) => pathname in answers,
      (route) => route.fulfill({ json: answers[new URL(route.request().url()).pathname] }),
    );
    await page.goto("/sozlamalar/tanilmaganlar?tur=odamlar&id=0");
    await expect(page.getByRole("heading", { name: "Bu kim?" })).toBeVisible();
    await expect(page.getByText("Yoki ro'yxatdagi operator")).toBeAttached();
    await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
    await saveScreenshot(page, "12-sozlamalar-bu-kim");
  });
});
