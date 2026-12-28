/** Page 4, Operatorlar: who did how much, and the leads behind every number. */
import type { Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { expect, isPhone, signIn, test } from "../support/demo";
import { countLeads, cutTables, expectFitsNarrowPhone, numberIn, openRow, pastDays, rowsOf } from "../support/leads";
import { saveScreenshot } from "../support/screenshot";

type Schemas = components["schemas"];
type OperatorTable = Schemas["OperatorTable"];
type LeadList = Schemas["LeadPage"];

const rows = (page: Page) => rowsOf(page, "Kim qancha ishladi");
const title = (page: Page) => page.getByRole("heading", { level: 1 });
const total = (page: Page) => page.getByRole("heading", { name: /ta lidga ishlov berildi$/ });

const card = (page: Page, name: string) =>
  page.locator("section").filter({ has: page.getByRole("heading", { name, exact: true }) });

/** Tashkent is five hours ahead of UTC all year. */
const TASHKENT = 5 * 3_600_000;
const DAY = 86_400_000;

type Work = [name: string, handled: number][];

/** Name and number of leads of every operator, as they stand on the screen. */
async function shownWork(page: Page): Promise<Work> {
  const [names, numbers] = isPhone()
    ? [rows(page).locator("a > div:first-child > div:first-child"), rows(page).locator("a > div:first-child > div:last-child")]
    : [rows(page).locator("td:nth-child(1)"), rows(page).locator("td:nth-child(2)")];
  const handled = (await numbers.allInnerTexts()).map(numberIn);
  return (await names.allInnerTexts()).map((name, index) => [name.trim(), handled[index] ?? NaN]);
}

const workOf = ({ rows: all }: OperatorTable): Work =>
  all.map(({ operator, work }) => [operator?.name ?? "Noma'lum operator", work.handled]);

const byName = (work: Work) => [...work].sort(([a], [b]) => a.localeCompare(b));

test("the table is that of the API, whoever did most stands first", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { address, query } = await pastDays(api, 7);
  const table = await api.get<OperatorTable>(`/api/operators?${query}`);
  await page.goto(`/operatorlar?${address}`);
  expect(numberIn(await total(page).innerText())).toBe(table.total?.handled);

  const shown = await shownWork(page);
  expect(byName(shown)).toEqual(byName(workOf(table)));
  const counts = shown.map(([, handled]) => handled);
  expect(counts).toEqual([...counts].sort((a, b) => b - a));
});

test("how soon the whole centre answers: the average, the median and nine of ten", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { address, query } = await pastDays(api, 7);
  const { total: work } = await api.get<OperatorTable>(`/api/operators?${query}`);
  await page.goto(`/operatorlar?${address}`);
  const speed = card(page, "Javob tezligi");
  await expect(speed).toContainText(`${work?.response.leads} ta lid bo'yicha`);
  await expect(speed.getByRole("rowheader")).toHaveText(["O'rtacha", "Yarmi shundan tez", "10 tadan 9 tasi shundan tez"]);
  await expect(speed.getByRole("cell").filter({ hasText: /daqiqa|soat|kun/ })).toHaveCount(6);
});

test("an operator opens with the same number, and the list behind it is as long", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { address, query } = await pastDays(api, 30);
  await page.goto(`/operatorlar?${address}`);
  await expect(rows(page).first()).toBeVisible();
  const [[name, handled] = ["", 0]] = await shownWork(page);

  await openRow(rows(page).first());
  await expect(title(page)).toHaveText(name);
  expect(numberIn(await total(page).innerText())).toBe(handled);
  const id = /\/operatorlar\/(\d+)\?/.exec(page.url())?.[1];
  const leads = await api.get<LeadList>(`/api/leads?${query}&operator_id=${id}&by=work&page_size=30`);
  const newest = card(page, "Ishlov berilgan lidlar").locator(isPhone() ? "li" : "tbody tr");
  await expect(newest).toContainText(leads.items.slice(0, 10).map(({ full_name: person }) => person ?? ""));

  await page.getByRole("link", { name: /^Hammasi, / }).click();
  expect(await countLeads(page)).toBe(handled);
  await expect(page.getByRole("combobox", { name: "Davr nimaga tegishli" })).toHaveValue("work");
  await expect(rowsOf(page, "Lidlar")).toContainText(leads.items.map(({ full_name: person }) => person ?? ""));

  // Back step by step, with the period that was chosen at the beginning
  await page.goBack();
  await expect(title(page)).toHaveText(name);
  await page.getByRole("link", { name: "Orqaga" }).click();
  await expect(title(page)).toHaveText("Operatorlar");
  await expect(page).toHaveURL(`/operatorlar?${address}`);
});

test("a day, a week and a month are one tap away", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  await page.goto("/operatorlar");
  await expect(rows(page).first()).toBeVisible();
  const daysAgo = (days: number) => new Date(Date.now() + TASHKENT - days * DAY).toISOString().slice(0, 10);

  // The week is what the page starts with, so its address needs no period
  const lengths = [["Kun", 1, "?period=today"], ["Oy", 30, "?period=30d"], ["Hafta", 7, ""]] as const;
  for (const [name, days, search] of lengths) {
    await page.getByRole("group", { name: "Davr" }).getByText(name, { exact: true }).click();
    await expect(page).toHaveURL(`/operatorlar${search}`);
    // Calls of today keep coming while the test runs, so the two are read again if they differ
    await expect(async () => {
      await page.reload();
      const table = await api.get<OperatorTable>(`/api/operators?from=${daysAgo(days - 1)}&to=${daysAgo(0)}`);
      const nothing = page.getByRole("heading", { name: /hech narsa yo'q/ });
      await expect(table.rows.length > 0 ? rows(page).first() : nothing).toBeVisible();
      expect(byName(await shownWork(page))).toEqual(byName(workOf(table)));
    }).toPass({ timeout: 30_000 });
  }
});

test("the chart has a table with the work of every day", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { address, query } = await pastDays(api, 14);
  const { total: daily } = await api.get<Schemas["OperatorsDaily"]>(`/api/operators/daily?${query}`);
  await page.goto(`/operatorlar?${address}`);
  const chart = card(page, "Kunlik ish");
  await expect(chart.locator(".recharts-surface")).toBeVisible();
  await chart.getByRole("button", { name: "Jadval" }).click();
  await expect(chart.locator("tbody tr")).toHaveCount(daily.length);
  const perDay = await chart.locator("tbody tr").evaluateAll((lines) =>
    lines.map((line) => [...line.querySelectorAll("td")].reduce((sum, cell) => sum + Number(cell.textContent), 0)),
  );
  expect(perDay).toEqual(daily.map(({ handled }) => handled));
});

test("an operator finds only the own work", async ({ page }) => {
  const api = await signIn(page, "operator");
  const { address, query } = await pastDays(api, 30);
  const own = await api.get<OperatorTable>(`/api/operators?${query}`);
  await page.goto(`/operatorlar?${address}`);
  expect(numberIn(await total(page).innerText())).toBe(own.total?.handled);
  await expect(page.getByRole("heading", { name: "Kim qancha ishladi" })).toHaveCount(0);

  // The page of a colleague shows nothing of the colleague, whoever knows its address
  const other = own.rows[0]?.operator?.id === 1 ? 2 : 1;
  await page.goto(`/operatorlar/${other}?${address}`);
  await expect(title(page)).toHaveText("Bunday operator topilmadi");
  await expect(total(page)).toHaveCount(0);
});

test("both pages fit the narrowest phone", async ({ page }) => {
  test.skip(!isPhone());
  const api = await signIn(page, "rahbar");
  const { address } = await pastDays(api, 30);
  for (const path of ["/operatorlar", "/operatorlar/1"]) {
    await page.goto(`${path}?${address}`);
    await expect(total(page)).toBeVisible();
    await expect(page.locator(".recharts-surface")).toBeVisible();
    await expectFitsNarrowPhone(page);
  }
});

test("on a computer no column is cut off", async ({ page }) => {
  test.skip(isPhone(), "a phone has blocks instead of tables");
  const api = await signIn(page, "rahbar");
  const { address } = await pastDays(api, 30);
  const { rows: all } = await api.get<OperatorTable>("/api/operators");
  const pages = ["/operatorlar", ...all.slice(0, 4).map(({ operator }) => `/operatorlar/${operator?.id ?? 0}`)];
  for (const width of [1024, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    for (const path of pages) {
      await page.goto(`${path}?${address}`);
      await expect(page.getByRole("main").getByRole("table").first()).toBeVisible();
      await expect(page.locator(".recharts-surface")).toBeVisible();
      expect(await cutTables(page), `${path}, ${width} px`).toEqual([]);
    }
  }
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  for (const [colorScheme, suffix] of [["light", ""], ["dark", "-qorongi"]] as const) {
    test(`04 operatorlar${suffix}`, async ({ page }) => {
      test.skip(colorScheme === "dark" && !isPhone(), "one dark picture is enough");
      await page.emulateMedia({ colorScheme });
      await signIn(page, "rahbar");
      await page.goto("/operatorlar");
      await expect(rows(page).first()).toBeVisible();
      await saveScreenshot(page, `04-operatorlar${suffix}`);
    });
  }

  test("04 bitta operator", async ({ page }) => {
    await signIn(page, "rahbar");
    await page.goto("/operatorlar");
    await openRow(rows(page).first());
    await expect(page.getByRole("link", { name: /^Hammasi, / })).toBeVisible();
    if (!isPhone()) await expect(page.locator(".recharts-surface")).toBeVisible();
    await page.mouse.move(0, 0); // otherwise a row is marked where the mouse has clicked
    await saveScreenshot(page, "04-operatorlar-bitta-operator");
  });

  test("04 operatorning o'zi va u ko'radigan lid", async ({ page }) => {
    test.skip(!isPhone(), "operators use their phones");
    const api = await signIn(page, "operator");
    await page.goto("/operatorlar");
    await expect(page.getByRole("link", { name: /^Hammasi, / })).toBeVisible();
    await saveScreenshot(page, "04-operatorlar-ozi");

    // Page 3, but from here: only an operator sees the phone partly hidden
    const { query } = await pastDays(api, 14);
    const { items } = await api.get<LeadList>(`/api/leads?${query}&by=work&status=keladi`);
    await page.goto(`/lidlar/${items.find(({ comments }) => comments > 0)?.id ?? 0}`);
    await expect(page.getByRole("heading", { name: "Tarix" })).toBeVisible();
    await saveScreenshot(page, "03-lidlar-kartochka-operator");
  });
});
