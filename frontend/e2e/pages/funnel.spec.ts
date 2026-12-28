/** Page 5, Voronka: the numbers of the API, the way into the funnel of one district, and on to the voucher page. */
import type { Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { type DemoApi, expect, isPhone, signIn, test } from "../support/demo";
import { cutTables } from "../support/leads";
import { saveScreenshot } from "../support/screenshot";

type Schemas = components["schemas"];
type Funnel = Schemas["Funnel"];

/** The last 30 days with data, whatever today is. */
async function lastMonth(api: DemoApi) {
  const { last_day: to } = await api.get<Schemas["Meta"]>("/api/meta");
  if (!to) throw new Error("the demo database has no leads");
  const from = new Date(Date.parse(to) - 29 * 86_400_000).toISOString().slice(0, 10);
  return { from, to, address: `period=custom&from=${from}&to=${to}`, query: `from=${from}&to=${to}` };
}

const chart = (page: Page) => page.getByRole("list", { name: "Voronka bosqichlari" });
const comparison = (page: Page) => page.getByRole("table", { name: "Taqqoslash" });

/** The figures at the right end of the six stages. */
const figures = (page: Page) =>
  chart(page)
    .getByRole("listitem")
    .evaluateAll((items) => items.map((item) => Number(item.querySelector(".text-lead")?.textContent.replace(/\s/g, ""))));

const countsOf = (stages: Funnel["stages"]) => stages.map(({ count }) => count);

test("the stages are those of the API, and the title names the step where most leads stopped", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  const { stages } = await api.get<Funnel>(`/api/funnel?${period.query}`);
  await page.goto(`/voronka?${period.address}`);

  await expect(chart(page).getByRole("listitem")).toHaveCount(6);
  expect(await figures(page)).toEqual(countsOf(stages));

  const lost = stages.slice(1, -1).map(({ count }, index) => (stages[index]?.count ?? 0) - (count ?? 0));
  await expect(page.getByRole("heading", { level: 2 }).first()).toContainText(` ${Math.max(...lost)} tasi`);
});

test("a row of the comparison opens the funnel of that district, and back returns", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  await page.goto(`/voronka?${period.address}`);
  await page.getByRole("radio", { name: "Tuman" }).check();
  await expect(page).toHaveURL(/group_by=district/);

  const { groups } = await api.get<Funnel>(`/api/funnel?${period.query}&group_by=district`);
  const [first] = groups;
  if (!first?.name) throw new Error("no district is known in the demo data");
  await expect(comparison(page).getByRole("row").nth(1)).toContainText(first.name);
  await expect(comparison(page).getByRole("row")).toHaveCount(1 + Math.min(groups.length, 8));
  const rest = page.getByRole("button", { name: /^Yana \d+ ta tuman$/ });
  await rest.click();
  await expect(comparison(page).getByRole("row")).toHaveCount(1 + groups.length);

  await comparison(page).getByRole("link", { name: first.name }).click();
  await expect(page).toHaveURL(new RegExp(`district_id=${first.id}&group_by=course`));
  await expect.poll(() => figures(page)).toEqual(countsOf(first.stages));
  await expect(page.getByRole("radio", { name: "Kurs" })).toBeChecked();

  await page.goBack();
  await expect(page.getByRole("radio", { name: "Tuman" })).toBeChecked();
});

test("the comparison can be sorted by any stage, on a phone too", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  await page.goto(`/voronka?${period.address}`);
  await comparison(page).getByRole("button", { name: "Keladi" }).click();
  const column = isPhone() ? 3 : 4; // a phone has no room for "Ishlov"
  const shares = await comparison(page).locator(`tbody td:nth-child(${column})`).allTextContents();
  const numbers = shares.map((text) => parseInt(text, 10));
  expect(numbers.length).toBeGreaterThan(3);
  expect(numbers).toEqual([...numbers].sort((a, b) => b - a));
});

test("can be narrowed to one operator, and the filter goes along to the voucher page", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  const { operators } = await api.get<Schemas["Meta"]>("/api/meta");
  const operator = `operator_id=${operators[0]?.id ?? 0}`;
  const everybody = countsOf((await api.get<Funnel>(`/api/funnel?${period.query}`)).stages);
  const own = countsOf((await api.get<Funnel>(`/api/funnel?${period.query}&${operator}`)).stages);
  expect(own[0]).toBeLessThan(everybody[0] ?? 0);

  await page.goto(`/voronka?${period.address}&${operator}`);
  await expect(chart(page).getByRole("listitem")).toHaveCount(6);
  expect(await figures(page)).toEqual(own);
  await page.goto(`/vaucher?${period.address}&${operator}`);
  const all = page.getByRole("group", { name: "Qaysilarini ko'rsatish" }).locator("label > span:first-of-type").first();
  await expect(all).toHaveText(String(own[0]));
});

test("the doubtful matches are one tap away and keep the filters", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  const { stages } = await api.get<Funnel>(`/api/funnel?${period.query}`);
  const toCheck = stages.find(({ stage }) => stage === "voucher")?.to_check;
  await page.goto(`/voronka?${period.address}`);
  await page.getByRole("link", { name: /tekshirib ko'ring$/ }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Vaucher solishtirish" })).toBeVisible();
  expect(new URL(page.url()).searchParams.get("from")).toBe(period.from);
  const tab = page.getByRole("radio", { name: /Tekshirib ko'ring/ });
  await expect(tab).toBeChecked();
  await expect(tab.locator("..")).toContainText(`${toCheck?.toLocaleString("en").replace(",", "\u00a0")}`);
});

test("a period without leads offers a way out", async ({ page }) => {
  await signIn(page, "rahbar");
  await page.goto("/voronka?period=custom&from=2020-01-01&to=2020-01-31&course_id=1");
  await expect(page.getByRole("heading", { name: "Bu filtr bo'yicha hech narsa yo'q" })).toBeVisible();
  await expect(comparison(page)).toHaveCount(0);
  await page.getByRole("button", { name: "Filtrlarni tozalash" }).click();
  await expect(page).not.toHaveURL(/course_id/);
});

test("the page fits the narrowest phone, and a row of the comparison is high enough for a thumb", async ({ page }) => {
  test.skip(!isPhone());
  await signIn(page, "rahbar");
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto("/voronka?period=30d");
  await expect(comparison(page)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(360);
  // The whole row opens the funnel of its course, not only the name in it
  const heights = await comparison(page)
    .locator("tbody tr")
    .evaluateAll((rows) => rows.map((row) => row.getBoundingClientRect().height));
  expect(Math.min(...heights)).toBeGreaterThanOrEqual(44);
});

test("on a computer no column of the comparison is cut off", async ({ page }) => {
  test.skip(isPhone(), "a phone shows four of the six stages");
  await signIn(page, "rahbar");
  for (const width of [1024, 1152, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    for (const by of ["course", "district", "source"]) {
      await page.goto(`/voronka?period=30d&group_by=${by}`);
      await expect(comparison(page)).toBeVisible();
      expect(await cutTables(page), `${by}, ${width} px`).toEqual([]);
    }
  }
});

test("the page is closed to operators", async ({ page }) => {
  await signIn(page, "operator");
  await page.goto("/voronka");
  await expect(page.getByRole("heading", { name: "Bu sahifaga ruxsat yo'q" })).toBeVisible();
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  for (const [colorScheme, suffix] of [["light", ""], ["dark", "-qorongi"]] as const) {
    test(`05 voronka${suffix}`, async ({ page }) => {
      test.skip(colorScheme === "dark" && !isPhone(), "one dark picture is enough");
      await page.emulateMedia({ colorScheme });
      await signIn(page, "rahbar");
      await page.goto("/voronka?period=30d");
      await expect(comparison(page).getByRole("row").nth(1)).toBeVisible();
      await saveScreenshot(page, `05-voronka${suffix}`);
      if (isPhone() && colorScheme === "light") {
        await page.getByRole("heading", { name: "Taqqoslash" }).evaluate((heading) => {
          const top = heading.getBoundingClientRect().top + window.scrollY;
          window.scrollTo(0, top - 84);
        });
        await saveScreenshot(page, "05-voronka-taqqoslash");
      }
    });
  }
});
