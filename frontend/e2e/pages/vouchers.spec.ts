/** Page 6, Vaucher solishtirish: one simple table, its counters, the details of a row, and the Excel file. */
import { readFile } from "node:fs/promises";
import type { Locator, Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { type DemoApi, expect, isPhone, signIn, test } from "../support/demo";
import { cutTables, expectFitsNarrowPhone } from "../support/leads";
import { saveScreenshot } from "../support/screenshot";

type Schemas = components["schemas"];
type MatchPage = Schemas["MatchPage"];

/** The last 30 days with data, whatever today is. */
async function lastMonth(api: DemoApi) {
  const { last_day: to } = await api.get<Schemas["Meta"]>("/api/meta");
  if (!to) throw new Error("the demo database has no leads");
  const from = new Date(Date.parse(to) - 29 * 86_400_000).toISOString().slice(0, 10);
  return { address: `period=custom&from=${from}&to=${to}`, query: `from=${from}&to=${to}` };
}

/** The four figures above the table, in their order: all, found, not found, to check. */
const figures = (page: Page) =>
  page
    .getByRole("group", { name: "Qaysilarini ko'rsatish" })
    .locator("label > span:first-of-type")
    .evaluateAll((spans) => spans.map((span) => Number(span.textContent.replace(/\s/g, ""))));

const numbersOf = ({ total, found, not_found, to_check }: MatchPage["counts"]) => [total, found, not_found, to_check];

const rows = (page: Page, name = "Lidlar") =>
  isPhone()
    ? page.getByRole("list", { name, exact: true }).getByRole("listitem")
    : page.getByRole("table", { name, exact: true }).locator("tbody tr");

/** Where a finger or a mouse opens a row. */
const opener = (row: Locator) => (isPhone() ? row.getByRole("link") : row.locator("td").nth(2));

const tab = (page: Page, name: string) => page.getByRole("radio", { name: new RegExp(`${name}$`) });

test("the counters are those of the API, and a tap on one of them filters the table", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  const { counts } = await api.get<MatchPage>(`/api/matching?${period.query}`);
  await page.goto(`/vaucher?${period.address}`);
  await expect(rows(page).first()).toBeVisible();
  expect(await figures(page)).toEqual(numbersOf(counts));

  // "Bor" is only as green as it is certain: neither to be checked nor one of several candidates
  const { found, to_check: toCheck, several } = counts;
  const spaced = (count: number | null) => String(count).replace(/\B(?=(\d{3})+$)/g, "\\s");
  await expect(page.getByText(new RegExp(`^«Bor» deyilgan ${spaced(found)} tadan`))).toHaveText(
    new RegExp(`tadan ${spaced(toCheck)} tasini tekshirib ko'ring, ?yana ${spaced(several)} tasida bir nechta nomzod bor\\.$`),
  );
  const sure = spaced((found ?? 0) - (toCheck ?? 0) - (several ?? 0));
  await expect(page.getByRole("img", { name: new RegExp(`^Bor: ${sure}, bor, lekin bir nechta nomzod: ${spaced(several)},`) })).toBeVisible();

  await tab(page, "Yo'q").check();
  await expect(page).toHaveURL(/result=not_found/);
  await expect(rows(page)).toHaveCount(Math.min(counts.not_found ?? 0, 50));
  await expect(rows(page).getByText("Bor", { exact: true })).toHaveCount(0);

  await tab(page, "Tekshirib ko'ring").check();
  await expect(rows(page)).toHaveCount(Math.min(counts.to_check ?? 0, 50));
  await expect(rows(page).getByText("Tekshirib ko'ring")).toHaveCount(Math.min(counts.to_check ?? 0, 50));
  expect(await figures(page)).toEqual(numbersOf(counts));

  await page.reload();
  await expect(tab(page, "Tekshirib ko'ring")).toBeChecked();
});

test("a row opens both people side by side; back closes it at the same place of the list", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  const { items } = await api.get<MatchPage>(`/api/matching?${period.query}&result=check&page_size=50`);
  const row = items[12];
  if (!row?.match?.citizen || !row.full_name) throw new Error("the demo data has too few doubtful matches");
  await page.goto(`/vaucher?${period.address}&result=check`);

  const line = rows(page).nth(12);
  await line.scrollIntoViewIfNeeded();
  const before = await page.evaluate(() => window.scrollY);
  await opener(line).click();
  const window_ = page.getByRole("dialog", { name: row.full_name });
  await expect(window_.getByRole("table")).toContainText(row.match.citizen.full_name);
  await expect(window_).toContainText(row.match.citizen.institution ?? "");
  await expect(window_.getByRole("link", { name: "Lid kartochkasini ochish" })).toHaveAttribute("href", `/lidlar/${row.id}`);

  await page.goBack();
  await expect(window_).toHaveCount(0);
  await expect(page).toHaveURL(/result=check$/);
  expect(await page.evaluate(() => window.scrollY)).toBe(before);

  // The close button does the same as "back": the next "back" leaves the page
  await opener(line).click();
  await page.getByRole("button", { name: "Yopish" }).click();
  await expect(page).toHaveURL(/result=check$/);
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("while the doubtful ones are loading, the rows of the old list cannot be opened", async ({ page }) => {
  await signIn(page, "rahbar");
  let release: () => void = () => undefined;
  const isLoading = new Promise<void>((resolve) => (release = resolve));
  await page.route(
    ({ pathname, searchParams }) => pathname === "/api/matching" && searchParams.get("result") === "check",
    async (route) => {
      await isLoading;
      await route.continue();
    },
  );
  await page.goto("/vaucher");
  const first = opener(rows(page).first());
  await first.click({ trial: true });
  await tab(page, "Tekshirib ko'ring").check();
  // The window of an old row would close by itself as soon as the new list arrives
  await expect(first.click({ trial: true, timeout: 1000 })).rejects.toThrow("intercepts pointer events");
  release();
  await first.click();
  await expect(page.getByRole("dialog").getByRole("table")).toBeVisible();
});

test("the rows of the sheet have their own numbers and only the filter that works for them", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  let release: () => void = () => undefined;
  const isLoading = new Promise<void>((resolve) => (release = resolve));
  await page.route(
    ({ pathname, searchParams }) => pathname === "/api/matching" && searchParams.get("subject") === "sheet",
    async (route) => {
      await isLoading;
      await route.continue();
    },
  );
  await page.goto("/vaucher");
  await expect(rows(page).first()).toBeVisible();
  await page.getByRole("radio", { name: "Kursga yozilganlar" }).check();
  await expect(page).toHaveURL(/subject=sheet/);
  // On a slow connection the numbers of the leads do not stand under the name of the sheet
  await expect(tab(page, "Jami").locator("..")).toHaveText("—Jami");
  await expect(rows(page)).toHaveCount(0);
  release();
  const { counts } = await api.get<MatchPage>("/api/matching?subject=sheet");
  await expect.poll(() => figures(page)).toEqual(numbersOf(counts));
  await expect(page.getByRole("group", { name: "Filtrlar" }).getByRole("button")).toHaveText(["Kurs"]);

  const { courses } = await api.get<Schemas["Meta"]>("/api/meta");
  const [course] = courses;
  if (!course) throw new Error("the demo database has no courses");
  await page.goto(`/vaucher?subject=sheet&course_id=${course.id}`);
  const narrowed = await api.get<MatchPage>(`/api/matching?subject=sheet&course_id=${course.id}`);
  await expect.poll(() => figures(page)).toEqual(numbersOf(narrowed.counts));
});

test("somebody is found by a part of the name or by the last digits of the phone", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { items } = await api.get<MatchPage>("/api/matching?subject=sheet&result=found&page_size=50");
  // Some numbers of the sheet are incomplete on purpose
  const row = items.find(({ full_name, phones }) => full_name && /^\+998\d{9}$/.test(phones[0] ?? ""));
  if (!row?.full_name || !row.phones[0]) throw new Error("the demo sheet has no found person");
  await page.goto("/vaucher?subject=sheet");
  const search = page.getByRole("searchbox", { name: "Ism yoki telefon" });

  await search.fill(row.full_name.toLowerCase());
  await expect(rows(page, "Kursga yozilganlar").first()).toContainText(row.full_name);
  await search.fill(row.phones[0].slice(-9));
  await expect(page).toHaveURL(new RegExp(`q=${row.phones[0].slice(-9)}`));
  await expect(rows(page, "Kursga yozilganlar").first()).toContainText(row.full_name);
  await search.fill("Bunday odam yo'q");
  await expect(page.getByRole("heading", { name: "«Bunday odam yo'q» bo'yicha hech kim topilmadi" })).toBeVisible();
});

test("the table is saved as an Excel file", async ({ page }) => {
  await signIn(page, "rahbar");
  await page.goto("/vaucher?result=check");
  await expect(rows(page).first()).toBeVisible();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Excel" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^Vaucher solishtirish .+\.xlsx$/);
  const file = await readFile(await download.path());
  expect(file.subarray(0, 2).toString()).toBe("PK"); // an .xlsx file is a ZIP archive
});

test("the rules are explained in a sheet that Esc closes", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { rules } = await api.get<MatchPage>("/api/matching?page_size=1");
  await page.goto("/vaucher");
  await page.getByRole("button", { name: "Qoidalar" }).click();
  const help = page.getByRole("dialog", { name: "Qoidalar qanday ishlaydi" });
  await expect(help.getByRole("heading", { level: 3 })).toHaveCount(3);
  // The dates are those of the settings, not "a certain day"
  for (const day of [rules.added_since, rules.voucher_since]) {
    const [year, , date] = day.split("-").map(Number);
    await expect(help.getByText(new RegExp(`${year}-yil ${date}-[a-z]+dan boshlab`))).not.toHaveCount(0);
  }
  await page.keyboard.press("Escape");
  await expect(help).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Qoidalar" })).toBeFocused();
});

test("a figure is never broken into two lines, also with the leads of half a year on the narrowest phone", async ({ page }) => {
  test.skip(!isPhone());
  await signIn(page, "rahbar");
  await page.goto("/vaucher?period=custom&from=2026-01-01&to=2026-12-31");
  await expect(rows(page).first()).toBeVisible();
  await expectFitsNarrowPhone(page);
  const figures_ = page.getByRole("group", { name: "Qaysilarini ko'rsatish" }).locator("label > span:first-of-type");
  const heights = await figures_.evaluateAll((all) => all.map((one) => one.getBoundingClientRect().height));
  expect(heights).toHaveLength(4);
  expect(Math.max(...heights)).toBeLessThan(30);
});

test("on a computer no column is cut off: the marks stand in the last one", async ({ page }) => {
  test.skip(isPhone(), "a phone has blocks instead of tables");
  await signIn(page, "rahbar");
  for (const width of [1024, 1152, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    for (const address of ["/vaucher?period=30d", "/vaucher?subject=sheet"]) {
      await page.goto(address);
      await expect(page.getByRole("main").getByRole("table")).toBeVisible();
      expect(await cutTables(page), `${address}, ${width} px`).toEqual([]);
    }
  }
});

test("the page is closed to operators", async ({ page }) => {
  await signIn(page, "operator");
  await page.goto("/vaucher");
  await expect(page.getByRole("heading", { name: "Bu sahifaga ruxsat yo'q" })).toBeVisible();
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  for (const [colorScheme, suffix] of [["light", ""], ["dark", "-qorongi"]] as const) {
    test(`06 vaucher${suffix}`, async ({ page }) => {
      test.skip(colorScheme === "dark" && !isPhone(), "one dark picture is enough");
      await page.emulateMedia({ colorScheme });
      await signIn(page, "rahbar");
      await page.goto("/vaucher");
      await expect(rows(page).first()).toBeVisible();
      await saveScreenshot(page, `06-vaucher${suffix}`);
      if (colorScheme === "dark") return;

      await tab(page, "Tekshirib ko'ring").check();
      await expect(page).toHaveURL(/result=check/);
      await expect(rows(page).first()).toBeVisible();
      // The guide explains the most doubtful kind of "bor": the first name fits, the surname is another one
      const dialog = page.getByRole("dialog");
      for (const row of await rows(page).all()) {
        await opener(row).click();
        await expect(dialog.getByRole("table")).toBeVisible();
        if ((await dialog.getByText("familiyasi boshqa", { exact: true }).count()) > 0) break;
        await page.keyboard.press("Escape");
        await expect(dialog).toBeHidden();
      }
      await saveScreenshot(page, "06-vaucher-tafsilot");
      await page.keyboard.press("Escape");
      if (isPhone()) {
        await page.getByRole("button", { name: "Qoidalar" }).click();
        await expect(page.getByRole("dialog")).toBeVisible();
        await saveScreenshot(page, "06-vaucher-qoidalar");
      }
    });
  }
});
