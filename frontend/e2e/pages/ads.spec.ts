/** Page 9, Reklama: what one person cost, the days, the campaigns, and why a price is missing. */
import type { Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { type DemoApi, expect, isPhone, signIn, test } from "../support/demo";
import { saveScreenshot } from "../support/screenshot";

type Schemas = components["schemas"];
type Ads = Schemas["Ads"];

/** The last 30 days with data, whatever today is. */
async function lastMonth(api: DemoApi) {
  const { last_day: to } = await api.get<Schemas["Meta"]>("/api/meta");
  if (!to) throw new Error("the demo database has no leads");
  const from = new Date(Date.parse(to) - 29 * 86_400_000).toISOString().slice(0, 10);
  return { address: `period=custom&from=${from}&to=${to}`, query: `from=${from}&to=${to}` };
}

/** "1214.03" as the panel writes it, without the spaces between thousands. */
function written(amount: string | null | undefined): string {
  if (amount === null || amount === undefined) return "—";
  const value = Number(amount);
  return Number.isInteger(value) ? String(value) : value.toFixed(2).replace(".", ",");
}

/** Everything a tile says, without spaces. */
const tile = async (page: Page, name: string) =>
  (await page.getByText(name, { exact: true }).locator("xpath=../..").innerText()).replace(/\s/g, "");

const campaigns = (page: Page) =>
  isPhone()
    ? page.getByRole("list", { name: "Kampaniyalar" }).getByRole("listitem")
    : page.getByRole("table", { name: "Kampaniyalar" }).locator("tbody tr");

async function expectPrices(page: Page, { summary, leads }: Ads) {
  const [costs] = summary.costs;
  if (!costs || !leads) throw new Error("the demo database has no advertising costs for these days");
  await expect.poll(() => tile(page, "Bitta «keladi» narxi")).toContain(`${written(costs.per_keladi)}$${leads.keladi}talid`);
  expect(await tile(page, "Bitta lid narxi")).toContain(`${written(costs.per_lead)}$${leads.leads}talid`);
  expect(await tile(page, "Bitta vaucher narxi")).toContain(`${written(costs.per_voucher)}$${leads.found ?? ""}talid`);
  const header = page.getByRole("heading", { name: "Sarf", exact: true }).locator("xpath=ancestor::header");
  expect((await header.innerText()).replace(/\s/g, "")).toContain(`${written(costs.spend)}$`);
}

test("prices, sum and campaigns are those of the API, also after another choice of course", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  const all = await api.get<Ads>(`/api/ads?${period.query}`);
  await page.goto(`/reklama?${period.address}`);
  await expectPrices(page, all);
  await expect(campaigns(page)).toHaveCount(all.campaigns.length);
  await expect(campaigns(page).first()).toContainText(all.campaigns[0]?.campaign ?? "");

  const { courses } = await api.get<Schemas["Meta"]>("/api/meta");
  const [course] = courses;
  if (!course) throw new Error("the demo database has no courses");
  await page.getByRole("button", { name: isPhone() ? "Filtr" : "Kurs", exact: true }).click();
  if (isPhone()) await page.getByRole("button", { name: /^Kurs/ }).click();
  await page.getByRole("checkbox", { name: course.name }).check();
  if (isPhone()) await page.getByRole("button", { name: "Ko'rsatish" }).click();
  await expect(page).toHaveURL(new RegExp(`course_id=${course.id}`));
  await expectPrices(page, await api.get<Ads>(`/api/ads?${period.query}&course_id=${course.id}`));
});

test("a phone shows two numbers of a campaign and the rest after a tap; a computer sorts the whole table", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  const { campaigns: rows } = await api.get<Ads>(`/api/ads?${period.query}`);
  await page.goto(`/reklama?${period.address}`);
  const first = campaigns(page).first();
  if (isPhone()) {
    const clicks = first.getByText("Bosishlar");
    await expect(first).toContainText("Kabinet lidi narxi");
    await expect(clicks).toBeHidden();
    await first.click();
    await expect(clicks).toBeVisible();
    return;
  }
  const byPrice = [...rows].sort((a, b) => Number(b.per_reported_lead ?? -1) - Number(a.per_reported_lead ?? -1));
  await page.getByRole("button", { name: "Kabinet lidi narxi" }).click();
  await expect(first).toContainText(byPrice[0]?.campaign ?? "");
});

test("filters of other pages do not change the figures here", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  await page.goto(`/reklama?${period.address}&district_id=11&operator_id=1`);
  await expectPrices(page, await api.get<Ads>(`/api/ads?${period.query}`));
});

test("a source that adverts do not pay for gets an explanation, and one tap leads back to the figures", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const period = await lastMonth(api);
  const { sources } = await api.get<Schemas["Meta"]>("/api/meta");
  for (const { id } of sources) {
    const { summary } = await api.get<Ads>(`/api/ads?${period.query}&source_id=${id}`);
    if (summary.reason !== "not_attributable") continue;
    await page.goto(`/reklama?${period.address}&source_id=${id}`);
    await expect(page.getByRole("heading", { name: "Bu manba uchun narx hisoblanmaydi" })).toBeVisible();
    await page.getByRole("button", { name: "Manba filtrini olib tashlash" }).click();
    await expect(page).not.toHaveURL(/source_id/);
    await expectPrices(page, await api.get<Ads>(`/api/ads?${period.query}`));
    return;
  }
  throw new Error("every source of the demo database is paid by adverts");
});

test("days without a report: the page says which days it is about, or that there are none", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const year = await api.get<Ads>("/api/ads?from=2026-01-01&to=2026-12-31");
  const first = year.summary.first_day;
  if (!first) throw new Error("the demo database has no advertising report");
  const shifted = (days: number) => new Date(Date.parse(first) + days * 86_400_000).toISOString().slice(0, 10);
  await page.goto(`/reklama?period=custom&from=${shifted(-5)}&to=${shifted(9)}`);
  await expect(page.getByText(/^Faqat .+ bo'yicha: qolgan kunlar reklama faylida yo'q yoki lidlari yuklanmagan\.$/)).toBeVisible();
  await page.goto(`/reklama?period=custom&from=${shifted(-40)}&to=${shifted(-30)}`);
  await expect(page.getByRole("heading", { name: "Bu davr uchun reklama sarfi yo'q" })).toBeVisible();
});

test("the page is closed to operators", async ({ page }) => {
  await signIn(page, "operator");
  await page.goto("/reklama");
  await expect(page.getByRole("heading", { name: "Bu sahifaga ruxsat yo'q" })).toBeVisible();
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  for (const [colorScheme, suffix] of [["light", ""], ["dark", "-qorongi"]] as const) {
    test(`09 reklama${suffix}`, async ({ page }) => {
      test.skip(colorScheme === "dark" && !isPhone(), "one dark picture is enough");
      await page.emulateMedia({ colorScheme });
      await signIn(page, "rahbar");
      await page.goto("/reklama?period=30d");
      await expect(page.locator(".recharts-surface").first()).toBeVisible();
      await saveScreenshot(page, `09-reklama${suffix}`);
      if (colorScheme === "dark") return;

      const list = campaigns(page).first();
      if (isPhone()) await list.click();
      await page.getByRole("heading", { name: "Kampaniyalar" }).evaluate((title) => {
        window.scrollTo({ top: title.getBoundingClientRect().top + window.scrollY - 70 });
      });
      await saveScreenshot(page, "09-reklama-kampaniyalar");
    });
  }
});
