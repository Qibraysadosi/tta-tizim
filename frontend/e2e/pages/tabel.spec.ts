/** Page 8, Tabel: the sheet on the screen is the one in the Word file; it can be read on a phone. */
import { readFile } from "node:fs/promises";
import type { Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { type DemoApi, expect, isPhone, signIn, test } from "../support/demo";
import { saveScreenshot } from "../support/screenshot";

type Schemas = components["schemas"];
type Tabel = Schemas["Tabel"];

/** "2026-12" counted back from today. */
function monthBack(count: number): string {
  const today = new Date(Date.now() + 5 * 3_600_000);
  return new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth() - count, 1)).toISOString().slice(0, 7);
}

const pathOf = (month: string) => `/api/tabel?year=${month.slice(0, 4)}&month=${Number(month.slice(5))}`;

/** The newest month with attendance, and its sheet. */
async function newestSheet(api: DemoApi): Promise<{ month: string; sheet: Tabel }> {
  for (let count = 0; count < 12; count++) {
    const sheet = await api.get<Tabel>(pathOf(monthBack(count)));
    if (sheet.rows.length > 0) return { month: monthBack(count), sheet };
  }
  throw new Error("the demo database has no attendance");
}

/** Hours as the sheet writes them. */
const shown = (hours: number | null) => (hours === null ? "" : String(hours).replace(".", ","));

const region = (page: Page) => page.getByRole("region", { name: /^Davomat tabeli, / });
const month = (page: Page) => page.getByRole("combobox", { name: "Oy" });
const count = (page: Page, students: number) => page.getByRole("heading", { name: `${students} ta o'quvchi` });

test("opens with the newest month and shows every student of it as the API gives them", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const newest = await newestSheet(api);
  await page.goto("/tabel");
  await expect(count(page, newest.sheet.rows.length)).toBeVisible();
  await expect(month(page)).toHaveValue(newest.month);

  const lines = region(page).locator("tbody tr");
  await expect(lines).toHaveCount(newest.sheet.rows.length);
  const last = newest.sheet.rows.length - 1;
  for (const position of [0, Math.floor(last / 2), last]) {
    const student = newest.sheet.rows[position];
    if (!student) throw new Error("the sheet has fewer rows than it said");
    await expect(lines.nth(position).locator("th, td")).toHaveText([
      String(position + 1),
      student.full_name,
      ...student.hours.map(shown),
      shown(student.total),
    ]);
  }
});

test("names and days stay in view while the sheet scrolls, up to the last student and the total", async ({ page }) => {
  await signIn(page, "rahbar");
  await page.goto("/tabel");
  const sheet = region(page);
  const [corner, total] = [
    sheet.getByRole("columnheader", { name: "F.I.Sh." }),
    sheet.getByRole("columnheader", { name: "JAMI" }),
  ];
  await expect(corner).toBeVisible();
  const frame = await sheet.boundingBox();
  if (!frame) throw new Error("the sheet is not on the screen");

  await sheet.evaluate((element) => element.scrollTo({ left: element.scrollWidth, top: element.scrollHeight }));
  const lastName = sheet.locator("tbody th").last();
  await expect(lastName).toBeInViewport({ ratio: 1 });
  await expect(total).toBeInViewport({ ratio: 1 });
  await expect(corner).toBeInViewport({ ratio: 1 });
  const [name, day] = [await lastName.boundingBox(), await total.boundingBox()];
  if (isPhone()) expect(name?.x).toBeCloseTo(frame.x, 0);
  expect(day?.y).toBeCloseTo(frame.y + 1, 0);

  // The page itself does not move sideways
  const { scrollWidth, clientWidth } = await page.evaluate(() => {
    const { scrollWidth, clientWidth } = document.documentElement;
    return { scrollWidth, clientWidth };
  });
  expect(scrollWidth).toBeLessThanOrEqual(clientWidth);
});

test("month and district live in the address: arrows, a reload and a link give the same sheet", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const newest = await newestSheet(api);
  await page.goto("/tabel");
  await expect(count(page, newest.sheet.rows.length)).toBeVisible();
  await page.getByRole("button", { name: "Oy: oldingisi" }).click();
  const before = await month(page).inputValue();
  expect(before < newest.month).toBe(true);
  await expect(page).toHaveURL(new RegExp(`month=${before}`));

  // A district that has students in this month
  const { districts } = await api.get<Schemas["Meta"]>("/api/meta");
  let chosen: { name: string; students: number } | null = null;
  for (const { id, name } of districts) {
    const { rows } = await api.get<Tabel>(`${pathOf(before)}&district_id=${id}`);
    if (rows.length > 0) {
      chosen = { name, students: rows.length };
      break;
    }
  }
  if (!chosen) throw new Error("no district has students");
  await page.getByRole("button", { name: "Tuman" }).first().click();
  await page.getByRole("searchbox").fill(chosen.name);
  await page.getByRole("checkbox", { name: chosen.name, exact: true }).first().check();
  if (isPhone()) await page.getByRole("button", { name: "Ko'rsatish" }).click();
  await expect(count(page, chosen.students)).toBeVisible();

  await page.reload();
  await expect(count(page, chosen.students)).toBeVisible();
  await expect(month(page)).toHaveValue(before);
});

test("the Word file is saved, and it is a real document", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  await page.goto("/tabel");
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Word yuklab olish" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^Davomat tabeli .+, barcha tumanlar\.docx$/);
  const file = await readFile(await download.path());
  expect(file.subarray(0, 4)).toEqual(Buffer.from("PK\u0003\u0004")); // a .docx file is a ZIP archive …
  expect(file.includes("word/document.xml")).toBe(true); // … with the document in it
  await expect(page.getByText(`Yuklab olindi: ${download.suggestedFilename()}`)).toBeVisible();

  const { items } = await api.get<Schemas["Page_ReportOut_"]>("/api/reports?kind=tabel_docx&page_size=1");
  expect(items[0]).toMatchObject({ file_name: download.suggestedFilename(), file_size: file.length });
});

test("an administrator is led to the page where a missing signer is written, others are not", async ({ page }) => {
  const api = await signIn(page, "admin");
  const { sheet } = await newestSheet(api);
  test.skip(sheet.signers.responsible_name !== "", "the demo database has a name here");
  await page.goto("/tabel");
  const write = page.getByRole("link", { name: "Sozlamalarda yozish" });
  await expect(write).toBeVisible();
  // Large enough for a thumb
  if (isPhone()) expect((await write.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  await write.click();
  await expect(page).toHaveURL(/\/sozlamalar\/tabel$/);
  await expect(page.getByRole("heading", { level: 1, name: "Tabel imzolovchilari" })).toBeVisible();

  await signIn(page, "rahbar");
  await page.goto("/tabel");
  await expect(page.getByText("ismi yozilmagan")).toBeVisible();
  await expect(page.getByRole("link", { name: "Sozlamalarda yozish" })).toHaveCount(0);
});

test("the page is closed to operators", async ({ page }) => {
  await signIn(page, "operator");
  await page.goto("/tabel");
  await expect(page.getByRole("heading", { name: "Bu sahifaga ruxsat yo'q" })).toBeVisible();
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  for (const [colorScheme, suffix] of [["light", ""], ["dark", "-qorongi"]] as const) {
    test(`08 tabel${suffix}`, async ({ page }) => {
      test.skip(colorScheme === "dark" && !isPhone(), "one dark picture is enough");
      await page.emulateMedia({ colorScheme });
      const api = await signIn(page, "admin");
      const { districts } = await api.get<Schemas["Meta"]>("/api/meta");
      const id = districts.find(({ name }) => name === "Yashnobod")?.id ?? 0;
      await page.goto(`/tabel?month=${monthBack(1)}&district_id=${id}`);
      await expect(region(page)).toBeVisible();
      await saveScreenshot(page, `08-tabel${suffix}`);
    });
  }
});
