/** Page 3, Lidlar: the list with its quick filters and search, its Excel file, and the card of one lead. */
import { readFile } from "node:fs/promises";
import type { Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { type DemoApi, expect, isPhone, signIn, test } from "../support/demo";
import { countLeads, cutTables, expectFitsNarrowPhone, openRow, pastDays, rowsOf } from "../support/leads";
import { saveScreenshot } from "../support/screenshot";

type Schemas = components["schemas"];
type Lead = Schemas["LeadRow"];
type LeadList = Schemas["LeadPage"];
type LeadDetail = Schemas["LeadDetail"];

const PAGE_SIZE = 30;

const rows = (page: Page) => rowsOf(page, "Lidlar");
const chip = (page: Page, name: string) =>
  page.getByRole("group", { name: "Tezkor filtrlar" }).getByRole("button", { name, exact: true });
const title = (page: Page) => page.getByRole("heading", { level: 1 });

/** The rows must be these leads, in this order. */
async function expectLeads(page: Page, leads: readonly Lead[]) {
  await expect(rows(page)).toHaveCount(leads.length);
  await expect(rows(page)).toContainText(leads.map(({ full_name: name }) => name ?? ""));
}

/** The first of the newest leads that has everything a test needs. */
async function findLead(api: DemoApi, query: string, isWanted: (detail: LeadDetail) => boolean): Promise<LeadDetail> {
  const { items } = await api.get<LeadList>(`/api/leads?${query}&page_size=100`);
  for (const { id } of items) {
    const detail = await api.get<LeadDetail>(`/api/leads/${id}`);
    if (isWanted(detail)) return detail;
  }
  throw new Error(`the demo data has no such lead: ${query}`);
}

test("the list is that of the API, page by page, and a link opens the same page of it", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { address, query } = await pastDays(api, 7);
  const list = (number: number) => api.get<LeadList>(`/api/leads?${query}&page_size=${PAGE_SIZE}&page=${number}`);
  const first = await list(1);
  await page.goto(`/lidlar?${address}`);
  expect(await countLeads(page)).toBe(first.total);
  await expectLeads(page, first.items);

  await page.getByRole("button", { name: "Keyingi" }).click();
  await expect(page).toHaveURL(/page=2$/);
  const second = await list(2);
  await expectLeads(page, second.items);
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await page.reload();
  await expectLeads(page, second.items);
});

test("a row names the district and the operator on every screen", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { address, query } = await pastDays(api, 7);
  const { items } = await api.get<LeadList>(`/api/leads?${query}&page_size=${PAGE_SIZE}`);
  const index = items.findIndex(({ district, operator }) => district !== null && operator !== null);
  const lead = items[index];
  if (!lead?.district || !lead.operator) throw new Error("no lead of the demo data has both");
  await page.goto(`/lidlar?${address}`);
  await expect(rows(page).nth(index)).toContainText(lead.district.name);
  await expect(rows(page).nth(index)).toContainText(lead.operator.name);
});

test("every quick filter gives the leads of the API, and several work together", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { address, query } = await pastDays(api, 30);
  await page.goto(`/lidlar?${address}`);
  const filters = {
    Qarovsiz: "neglected=true",
    Keladi: "status=keladi",
    "O'ylayapti": "status=oylayapti",
    "Ko'tarmadi": "status=kotarmadi",
    "Rad etdi": "status=rad_etdi",
    "Raqam yo'q": "status=raqam_yoq",
    Holatsiz: "status=none",
    Takroriy: "duplicates=true",
    Tanilmagan: "unrecognized=true",
  };
  for (const [name, parameter] of Object.entries(filters)) {
    const { total } = await api.get<LeadList>(`/api/leads?${query}&${parameter}`);
    await chip(page, name).click();
    await expect(page).toHaveURL(new RegExp(`${parameter}$`));
    await expect.poll(() => countLeads(page), name).toBe(total);
    await chip(page, name).click();
    await expect(chip(page, name)).toHaveAttribute("aria-pressed", "false");
  }

  await chip(page, "Keladi").click();
  await chip(page, "O'ylayapti").click();
  await chip(page, "Takroriy").click();
  const both = await api.get<LeadList>(`/api/leads?${query}&status=keladi&status=oylayapti&duplicates=true&page_size=${PAGE_SIZE}`);
  await expect.poll(() => countLeads(page)).toBe(both.total);
  await expectLeads(page, both.items);
  await page.reload();
  await expect(page.getByRole("button", { pressed: true })).toHaveText(["Keladi", "O'ylayapti", "Takroriy"]);
  await expectLeads(page, both.items);
});

test("the neglected leads are saved as a file for the call centre, which operators cannot take", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  await page.goto("/lidlar?period=30d");
  await chip(page, "Qarovsiz").click();
  await expect(page).toHaveURL(/neglected=true$/);
  await expect.poll(() => countLeads(page)).toBeGreaterThan(0);
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Excel" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^Qarovsiz lidlar [\d.]{10}-[\d.]{10}\.xlsx$/);
  const file = await readFile(await download.path());
  expect(file.subarray(0, 2).toString()).toBe("PK"); // an .xlsx file is a ZIP archive
  const { items } = await api.get<Schemas["Page_ReportOut_"]>("/api/reports?page_size=1");
  expect(items[0]).toMatchObject({ kind: "leads_xlsx", file_size: file.length, params: { neglected: true } });
  expect(items[0]?.first_day).toBe(items[0]?.params.from);

  await signIn(page, "operator");
  await page.goto("/lidlar?period=30d");
  await expect(rows(page).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Excel" })).toHaveCount(0);
});

test("a lead opens from the list, and back finds the list as it was left", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { address, query } = await pastDays(api, 30);
  const { items } = await api.get<LeadList>(`/api/leads?${query}&status=keladi&page_size=${PAGE_SIZE}`);
  await page.goto(`/lidlar?${address}&status=keladi`);
  const row = rows(page).nth(20);
  await row.scrollIntoViewIfNeeded();
  const place = await page.evaluate(() => window.scrollY);
  expect(place).toBeGreaterThan(0);

  for (const goBack of [() => page.goBack(), () => page.getByRole("link", { name: "Orqaga" }).click()]) {
    await openRow(row);
    await expect(title(page)).toHaveText(items[20]?.full_name ?? "");
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
    await goBack();
    await expect(chip(page, "Keladi")).toHaveAttribute("aria-pressed", "true");
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(place);
  }
});

test("the card: the text as it was written, the number to call, every call, and the voucher system", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { query } = await pastDays(api, 30);
  const { lead, raw_text: text, phones, events, match } = await findLead(
    api,
    `${query}&status=keladi`,
    (one) => one.match?.citizen?.group != null && one.phones.some((phone) => phone.is_valid) && one.lead.comments > 0,
  );
  await page.goto(`/lidlar/${lead.id}`);
  await expect(title(page)).toHaveText(lead.full_name ?? "");

  // Line by line, as the browser shows it
  const written = page.getByRole("heading", { name: "Kartochka matni" }).locator("xpath=following::p[1]");
  expect((await written.innerText()).trim()).toBe(text.trim());

  const number = phones.find((phone) => phone.is_valid)?.number;
  await expect(page.locator(`a[href="tel:${number}"]`).first()).toBeVisible();

  const history = page.locator("section").filter({ has: page.getByRole("heading", { name: "Tarix" }) });
  for (const { text: comment } of events) if (comment) await expect(history).toContainText(comment);

  const citizen = match?.citizen;
  const answer = page.locator("section").filter({ has: page.getByRole("heading", { name: "Vaucher tizimi" }) });
  await expect(answer).toContainText("Bor");
  await expect(answer).toContainText(citizen?.full_name ?? "");
  await answer.getByRole("link", { name: citizen?.group?.code ?? "" }).click();
  await expect(page).toHaveURL(`/guruhlar/${citizen?.group?.id}`);
});

test("somebody is found by a part of the name or by the last digits of the phone", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { address, query } = await pastDays(api, 30);
  const { items } = await api.get<LeadList>(`/api/leads?${query}&page_size=100`);
  const wanted = items.find(({ phone, full_name: name }) => /^\+\d{12}$/.test(phone ?? "") && (name ?? "").includes(" "));
  if (!wanted?.phone || !wanted.full_name) throw new Error("the demo data has no lead with a name and a phone");
  await page.goto(`/lidlar?${address}`);
  const search = page.getByRole("searchbox", { name: "Ism yoki telefon" });

  const digits = wanted.phone.slice(-7);
  await search.fill(digits);
  await expect(page).toHaveURL(new RegExp(`q=${digits}$`));
  const found = await api.get<LeadList>(`/api/leads?${query}&q=${digits}&page_size=${PAGE_SIZE}`);
  await expectLeads(page, found.items);
  // Who searched by a number wants to see the number
  await expect(rows(page).first()).toContainText(new RegExp(digits.replace(/(...)(..)(..)/, "$1\\s$2\\s$3")));

  await search.fill(wanted.full_name.toLowerCase());
  await expect(rows(page).first()).toContainText(wanted.full_name);
  await search.fill("bunday odam yo'q");
  await expect(page.getByRole("heading", { name: "Bu filtr bo'yicha hech narsa yo'q" })).toBeVisible();
  await page.getByRole("button", { name: "Filtrlarni tozalash" }).click();
  await expect(search).toHaveValue("");
  await expect(rows(page)).toHaveCount(PAGE_SIZE);
});

test("an operator sees only the own leads and no phone numbers", async ({ page }) => {
  const boss = await signIn(page, "rahbar");
  const api = await signIn(page, "operator");
  const { address, query } = await pastDays(api, 30);
  const own = await api.get<LeadList>(`/api/leads?${query}&page_size=${PAGE_SIZE}`);
  await page.goto(`/lidlar?${address}`);
  expect(await countLeads(page)).toBe(own.total);
  await expectLeads(page, own.items);
  await expect(chip(page, "Qarovsiz")).toHaveCount(0);

  await openRow(rows(page).first());
  await expect(page.getByRole("heading", { name: "Tarix" })).toBeVisible();
  await expect(page.locator('a[href^="tel:"]')).toHaveCount(0);
  await expect(page.getByText(/\+998(\s?\d){9}/)).toHaveCount(0);

  // The link of a colleague
  const { items: all } = await boss.get<LeadList>(`/api/leads?${query}&page_size=100`);
  const { items: mine } = await api.get<LeadList>(`/api/leads?${query}&page_size=100`);
  const foreign = all.find(({ id }) => id > (mine.at(-1)?.id ?? 0) && !mine.some((lead) => lead.id === id));
  if (!foreign) throw new Error("the demo data has only one operator");
  await page.goto(`/lidlar/${foreign.id}`);
  await expect(title(page)).toHaveText("Bunday lid topilmadi");
  await expect(page.getByText(foreign.full_name ?? "", { exact: true })).toHaveCount(0);
});

test("on a computer no column is cut off, whatever the list shows", async ({ page }) => {
  test.skip(isPhone(), "a phone has blocks instead of tables");
  const api = await signIn(page, "rahbar");
  const { address } = await pastDays(api, 30);
  for (const width of [1024, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    for (const list of ["", "&neglected=true", "&status=raqam_yoq", "&duplicates=true", "&q=00", "&by=work&operator_id=1"]) {
      await page.goto(`/lidlar?${address}${list}`);
      await expect(rows(page).first()).toBeVisible();
      expect(await cutTables(page), `${list}, ${width} px`).toEqual([]);
    }
  }
});

test("the list and the card fit the narrowest phone", async ({ page }) => {
  test.skip(!isPhone());
  const api = await signIn(page, "rahbar");
  const { address, query } = await pastDays(api, 30);
  await page.goto(`/lidlar?${address}&by=work&operator_id=1`);
  await expect(rows(page).first()).toBeVisible();
  await expectFitsNarrowPhone(page);
  const { lead } = await findLead(api, query, (one) => one.match?.citizen != null && one.other_applications.length > 0);
  await page.goto(`/lidlar/${lead.id}`);
  await expect(page.getByRole("heading", { name: "Tarix" })).toBeVisible();
  await expectFitsNarrowPhone(page);
});

test("of two numbers the one that is tapped is called", async ({ page }) => {
  test.skip(!isPhone());
  const api = await signIn(page, "rahbar");
  const { query } = await pastDays(api, 30);
  const { lead } = await findLead(api, query, ({ phones }) => phones.filter((phone) => phone.is_valid).length > 1);
  await page.goto(`/lidlar/${lead.id}`);
  const numbers = page.locator('a[href^="tel:"]');
  await expect(numbers.nth(1)).toBeVisible();
  // The places to tap are larger than the text and may overlap, but never the text of a neighbour
  const wrong = await numbers.evaluateAll((links) =>
    links.filter((link) => {
      link.scrollIntoView({ block: "center" });
      const text = document.createRange();
      text.selectNodeContents(link);
      const { left, width, top, bottom } = text.getBoundingClientRect();
      const isMissed = (y: number) => document.elementFromPoint(left + width / 2, y)?.closest("a") !== link;
      return isMissed(top + 1) || isMissed(bottom - 1);
    }).length,
  );
  expect(wrong).toBe(0);
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  for (const [colorScheme, suffix] of [["light", ""], ["dark", "-qorongi"]] as const) {
    test(`03 lidlar${suffix}`, async ({ page }) => {
      test.skip(colorScheme === "dark" && !isPhone(), "one dark picture is enough");
      await page.emulateMedia({ colorScheme });
      await signIn(page, "rahbar");
      await page.goto("/lidlar");
      await expect(rows(page).first()).toBeVisible();
      await saveScreenshot(page, `03-lidlar${suffix}`);
    });
  }

  test("03 lid kartochkasi", async ({ page }) => {
    const api = await signIn(page, "rahbar");
    const { query } = await pastDays(api, 14);
    const { lead } = await findLead(
      api,
      `${query}&status=keladi`,
      ({ lead: { is_eligible: isEligible }, match, events, phones }) =>
        isEligible === true && match?.citizen?.group != null && match.to_check && events.length > 2 && phones[0]?.is_valid === true,
    );
    await page.goto(`/lidlar/${lead.id}`);
    await expect(page.getByRole("heading", { name: "Tarix" })).toBeVisible();
    await saveScreenshot(page, "03-lidlar-kartochka");
    if (!isPhone()) return;
    await page.getByRole("heading", { name: "Vaucher tizimi" }).evaluate((heading) => {
      const top = heading.closest("section")?.getBoundingClientRect().top ?? 0;
      window.scrollTo(0, top - (document.querySelector("header")?.offsetHeight ?? 0)); // the title bar stays in view
    });
    await saveScreenshot(page, "03-lidlar-kartochka-vaucher");
  });
});
