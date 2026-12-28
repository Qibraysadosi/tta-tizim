/** Page 2, Bosh sahifa: the figures are those of the API, and each of them opens a list with exactly as many rows. */
import type { Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { expect, isPhone, signIn, test } from "../support/demo";
import { countLeads, expectFitsNarrowPhone, numberIn } from "../support/leads";
import { saveScreenshot } from "../support/screenshot";

type Schemas = components["schemas"];
type Overview = Schemas["Overview"];

/** Opens the page and gives the very answer that its figures are made of. */
async function openHome(page: Page, address = "/"): Promise<Overview> {
  const [response] = await Promise.all([
    page.waitForResponse((answer) => new URL(answer.url()).pathname === "/api/overview"),
    page.goto(address),
  ]);
  const overview = (await response.json()) as Overview;
  await expect(card(page, "Qo'ng'iroqlar natijasi")).toBeVisible();
  return overview;
}

const card = (page: Page, title: string) =>
  page.locator("section").filter({ has: page.getByRole("heading", { name: title, exact: true }) });

const FIRST = /^(Bugungi|Kechagi) lidlar|kuni kelgan lidlar/;

const tile = (page: Page, name: RegExp) => page.getByRole("main").getByRole("link", { name });

/** The figure of a tile as it is printed: "95,3%", "0,74 $". */
const figure = async (page: Page, name: RegExp) =>
  (await tile(page, name).locator("p").nth(1).innerText()).replace(/\s+/g, " ").trim();

const comma = (value: number, digits: number) => String(Number(value.toFixed(digits))).replace(".", ",");
const percent = (share: number | null) => (share === null ? "—" : `${comma(share * 100, 1)}%`);

/** Leads and calls keep coming while the test runs: two figures that were read a second apart get another chance. */
const eventually = (check: () => Promise<void>) => expect(check).toPass({ timeout: 40_000 });

test("the figures are those of the API", async ({ page }) => {
  await signIn(page, "rahbar");
  const { tiles, statuses } = await openHome(page);
  expect(numberIn(await figure(page, /^Qarovsiz lidlar/))).toBe(tiles.neglected.count);
  expect(numberIn(await figure(page, /^Shu hafta «keladi»/))).toBe(tiles.week_keladi.value);
  expect(numberIn(await figure(page, /^Imtihonga qo'yilmaydi/))).toBe(tiles.not_admitted);
  expect(await figure(page, /^Ishlov berilgan/)).toBe(percent(tiles.processed_share.value));

  // How many of the found ones are doubtful always stands beside the share
  expect(await figure(page, /^Vaucher tizimida bor/)).toBe(percent(tiles.voucher_coverage.value));
  const { to_check: toCheck, several } = tiles.voucher_coverage;
  await expect(tile(page, /^Vaucher tizimida bor/)).toContainText(`${toCheck} tasi tekshirilsin`);
  await expect(tile(page, /^Vaucher tizimida bor/)).toContainText(`${several} tasida bir nechta nomzod`);
  // The owner's question 5 is about the people who come, not about the leads
  await expect(tile(page, /^Bitta lid narxi/)).toContainText(/bitta «keladi» [\d,]+/);

  const legend = card(page, "Qo'ng'iroqlar natijasi").getByRole("listitem");
  const counts = (await legend.allInnerTexts()).map(numberIn);
  if (!statuses) throw new Error("the demo database has no leads of this week");
  const { keladi, oylayapti, kotarmadi, rad_etdi, raqam_yoq, none } = statuses;
  expect(counts).toEqual([keladi, oylayapti, kotarmadi, rad_etdi, raqam_yoq, none]);
  expect(counts.reduce((sum, count) => sum + count, 0)).toBe(tiles.leads.value);
});

test("a day that is not over stands beside the same part of the day before", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { tiles, as_of: asOf } = await openHome(page);
  const { value, previous, previous_until: until } = tiles.today_leads;
  test.skip(value === null || until === null, "no lead of today is in the demo data yet");
  expect(Date.parse(asOf ?? "") - Date.parse(until ?? "")).toBe(86_400_000);
  await expect(tile(page, FIRST)).toContainText(`kecha shu vaqtgacha ${previous} ta`);
  await expect(tile(page, /^Shu hafta «keladi»/)).toContainText(`o'tgan hafta shu vaqtgacha ${tiles.week_keladi.previous} ta`);

  // Counted by hand: the leads of yesterday that had arrived by then
  const day = new Date(Date.parse(until ?? "") + 5 * 3_600_000).toISOString().slice(0, 10);
  const { items } = await api.get<Schemas["LeadPage"]>(`/api/leads?from=${day}&to=${day}&page_size=200`);
  expect(items.filter(({ received_at }) => Date.parse(received_at) <= Date.parse(until ?? "")).length).toBe(previous);
});

test("every figure opens a list with exactly as many leads, and back returns to it", async ({ page }) => {
  await signIn(page, "rahbar");
  for (const name of [FIRST, /^Qarovsiz lidlar/, /^Shu hafta «keladi»/]) {
    await eventually(async () => {
      await openHome(page);
      const shown = numberIn(await figure(page, name));
      await tile(page, name).click();
      expect(await countLeads(page), String(name)).toBe(shown);
    });
    await page.goBack();
    await expect(tile(page, name)).toBeVisible();
  }

  await openHome(page);
  const entries = card(page, "Qo'ng'iroqlar natijasi").getByRole("link");
  for (const index of (await entries.all()).keys()) {
    await eventually(async () => {
      await openHome(page);
      const shown = numberIn(await entries.nth(index).innerText());
      await entries.nth(index).click();
      expect(await countLeads(page), page.url()).toBe(shown);
    });
  }
});

test("every defect of the cards that a list can show opens a list as long as its number", async ({ page }) => {
  await signIn(page, "rahbar");
  await openHome(page, "/?period=30d");
  const quality = card(page, "Ma'lumot sifati");
  await expect(quality.getByRole("listitem")).toHaveCount(5);
  const names = await quality.getByRole("link").allInnerTexts();
  expect(names.length).toBeGreaterThan(0);
  for (const index of names.keys()) {
    await eventually(async () => {
      await openHome(page, "/?period=30d");
      const row = quality.getByRole("link").nth(index);
      const shown = numberIn(/([\d\s]+?)\s*[\d,]+%$/.exec(await row.innerText())?.[1] ?? "");
      await row.click();
      expect(await countLeads(page), page.url()).toBe(shown);
    });
  }
});

test("every alert has its number and opens exactly these rows", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { alerts } = await openHome(page);
  expect(alerts.length).toBeGreaterThan(0); // the demo data has students who are not admitted
  const lines = card(page, "E'tibor bering").getByRole("listitem");
  await expect(lines).toHaveCount(alerts.length);

  for (const [index, { count, target }] of alerts.entries()) {
    const line = lines.nth(index);
    if (count !== null) await expect(line).toHaveText(new RegExp(`^${count} `));
    if (target === "groups") {
      const { search } = new URL((await line.getByRole("link").getAttribute("href")) ?? "", page.url());
      const { total } = await api.get<Schemas["StudentPage"]>(`/api/groups/exam${search}`);
      expect(total, search).toBe(count);
    } else if (target === "leads") {
      await eventually(async () => {
        const current = (await openHome(page)).alerts[index]?.count;
        await line.getByRole("link").click();
        expect(await countLeads(page)).toBe(current);
      });
      await openHome(page);
    } else {
      await expect(line.getByRole("link")).toHaveCount(0); // files and settings are the work of the administrator
    }
  }
});

test("the chart shows a month or a week, and the same days as a table", async ({ page }) => {
  await signIn(page, "rahbar");
  const { series } = await openHome(page);
  const days = series.slice(0, series.findLastIndex(({ leads }) => leads > 0) + 1);
  const chart = card(page, "Kunlik lidlar");
  await expect(chart.locator(".recharts-surface")).toBeVisible();
  await chart.getByRole("button", { name: "Jadval" }).click();

  const inTable = async () => (await chart.locator("tbody td").allInnerTexts()).reduce((sum, text) => sum + numberIn(text), 0);
  const inSeries = (shown: typeof days) => shown.reduce((sum, { leads }) => sum + leads, 0);
  await expect(chart.locator("tbody tr")).toHaveCount(Math.min(days.length, 30));
  expect(await inTable()).toBe(inSeries(days.slice(-30)));
  await chart.getByText("7 kun", { exact: true }).click();
  await expect(chart.locator("tbody tr")).toHaveCount(7);
  expect(await inTable()).toBe(inSeries(days.slice(-7)));
});

test("a course is one tap away, and its filter goes along to the lists and back to the home page", async ({ page }) => {
  await signIn(page, "rahbar");
  await openHome(page, "/?period=30d");
  const largest = card(page, "Lidlar qaysi kursga").getByRole("listitem").first().getByRole("link");
  await eventually(async () => {
    await openHome(page, "/?period=30d");
    const [, count = ""] = /([\d\s]+?)\s*[\d,]+%$/.exec(await largest.innerText()) ?? [];
    await largest.click();
    expect(await countLeads(page)).toBe(numberIn(count));
  });
  await expect(page).toHaveURL(/\/lidlar\?period=30d&course_id=\d+$/);
  const { search } = new URL(page.url());

  const answer = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/overview");
  await page.getByRole("navigation", { name: "Asosiy menyu" }).getByRole("link", { name: "Bosh sahifa" }).click();
  await expect(page).toHaveURL(`/${search}`);
  const { tiles } = (await (await answer).json()) as Overview;
  await expect(tile(page, FIRST)).toContainText(`30 kunda ${tiles.leads.value} ta`);
  await expect(tile(page, /^Qarovsiz lidlar/)).toHaveAttribute("href", `/lidlar${search}&neglected=true`);
  // One course alone is not compared with anything
  await expect(card(page, "Lidlar qaysi tumandan")).toBeVisible();
  await expect(card(page, "Lidlar qaysi kursga")).toHaveCount(0);
});

test("an operator finds the own work and no link that leads to a refusal", async ({ page }) => {
  await signIn(page, "operator");
  const { work } = await openHome(page);
  expect(numberIn(await figure(page, /^7 kunda ishlov berildi/))).toBe(work?.handled.value);
  for (const closed of ["Qarovsiz lidlar", "Imtihonga qo'yilmaydi", "Bitta lid narxi", "E'tibor bering"]) {
    await expect(page.getByText(closed)).toHaveCount(0);
  }
  await eventually(async () => {
    await openHome(page);
    const shown = numberIn(await figure(page, /^7 kunda ishlov berildi/));
    await tile(page, /^7 kunda ishlov berildi/).click();
    expect(await countLeads(page)).toBe(shown);
  });

  await openHome(page);
  const links = await page.getByRole("main").getByRole("link").evaluateAll((all) => all.map((one) => one.getAttribute("href")));
  for (const link of new Set(links)) {
    await page.goto(link ?? "");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(/^(Lidlar|Operatorlar)$/);
  }
});

test("the first screen of a phone says what is going on", async ({ page }) => {
  test.skip(!isPhone(), "a wide screen shows it anyway");
  await signIn(page, "rahbar");
  await openHome(page);
  // Not the whole tile: its outer hairline lies under the edge of the screen
  const isSeen = { ratio: 0.95 };
  const names = [FIRST, /^Ishlov/, /^Qarovsiz/, /^Shu hafta/, /^Vaucher/, /^Imtihonga/, /^Bitta lid narxi/];
  for (const name of names) await expect(tile(page, name)).toBeInViewport(isSeen);
  await expect(card(page, "E'tibor bering").getByRole("listitem").first()).toBeInViewport(isSeen);
  await expectFitsNarrowPhone(page);
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  for (const [colorScheme, suffix] of [["light", ""], ["dark", "-qorongi"]] as const) {
    test(`02 bosh sahifa${suffix}`, async ({ page }) => {
      test.skip(colorScheme === "dark" && !isPhone(), "one dark picture is enough");
      await page.emulateMedia({ colorScheme });
      await signIn(page, "rahbar");
      await openHome(page);
      if (!isPhone()) await expect(page.locator(".recharts-surface")).toBeVisible();
      await saveScreenshot(page, `02-bosh-sahifa${suffix}`);
    });
  }

  test("02 bosh sahifa, operator", async ({ page }) => {
    test.skip(!isPhone(), "operators use their phones");
    await signIn(page, "operator");
    await openHome(page);
    await saveScreenshot(page, "02-bosh-sahifa-operator");
  });
});
