/** Page 10, Hisobotlar: one tap gives a file that really opens; earlier files can be taken again or deleted. */
import { readFile } from "node:fs/promises";
import type { Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { expect, isPhone, signIn, test } from "../support/demo";
import { saveScreenshot } from "../support/screenshot";

type Schemas = components["schemas"];
type Reports = Schemas["Page_ReportOut_"];

const NEWEST = "/api/reports?page_size=1";

/** Does this and returns the file that the browser saves meanwhile. */
async function saved(page: Page, action: () => Promise<unknown>) {
  const [download] = await Promise.all([page.waitForEvent("download"), action()]);
  return { name: download.suggestedFilename(), content: await readFile(await download.path()) };
}

const history = (page: Page) =>
  isPhone()
    ? page.getByRole("list", { name: "Oldingi hisobotlar" }).getByRole("listitem")
    : page.getByRole("table", { name: "Oldingi hisobotlar" }).locator("tbody tr");

/** "2026-12-21" -> "21.12.2026", as in the names of the files. */
const numeric = (day: string) => day.split("-").reverse().join(".");

test("one tap gives the summary of a day as a PDF, and it is the first in the list", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  await page.goto("/hisobotlar");
  const day = await page.getByRole("combobox", { name: "Kun" }).inputValue();
  const file = await saved(page, () => page.getByRole("button", { name: "PDF yuklab olish: Kunlik xulosa" }).click());
  expect(file.name).toBe(`Kunlik xulosa ${numeric(day)}.pdf`);
  expect(file.content.subarray(0, 5).toString()).toBe("%PDF-");
  expect(file.content.subarray(-8).toString()).toContain("%%EOF"); // it has arrived to its end
  await expect(page.getByText(`Yuklab olindi: ${file.name}`)).toBeVisible();

  const { items } = await api.get<Reports>(NEWEST);
  expect(items[0]).toMatchObject({ kind: "daily_pdf", first_day: day, file_name: file.name, file_size: file.content.length });
  await expect(history(page).first()).toContainText("Kunlik xulosa");
  await expect(history(page).first()).toContainText("Demo rahbar");
});

for (const [unit, title] of [["Hafta", "Haftalik hisobot"], ["Oy", "Oylik hisobot"]] as const) {
  test(`${title}: the arrows change the period, and the Excel file is about exactly these days`, async ({ page }) => {
    const api = await signIn(page, "rahbar");
    await page.goto("/hisobotlar");
    const choice = page.getByRole("combobox", { name: unit });
    const usual = await choice.inputValue();
    await page.getByRole("button", { name: `${unit}: oldingisi` }).click();
    const from = await choice.inputValue();
    expect(from < usual).toBe(true);

    const file = await saved(page, () => page.getByRole("button", { name: `Excel yuklab olish: ${title}` }).click());
    const { items } = await api.get<Reports>(NEWEST);
    const [report] = items;
    if (!report?.last_day) throw new Error("the report is not in the list");
    const next = new Date(Date.parse(report.last_day) + 86_400_000).toISOString().slice(0, 10);
    expect([report.first_day, next]).toEqual([from, usual]);
    expect(file.name).toBe(`${title} ${numeric(from)}-${numeric(report.last_day)}.xlsx`);
    expect(file.content.length).toBe(report.file_size);
    expect(file.content.subarray(0, 4)).toEqual(Buffer.from("PK\u0003\u0004")); // an .xlsx file is a ZIP archive …
    expect(file.content.includes("xl/workbook.xml")).toBe(true); // … with a workbook in it
  });
}

test("an earlier report is taken again; an administrator deletes it after a question that names the file", async ({ page }) => {
  const api = await signIn(page, "admin");
  const { last_day: day } = await api.get<Schemas["Meta"]>("/api/meta");
  const report = await api.post<Schemas["ReportOut"]>("/api/reports", { kind: "daily_pdf", day });
  const { total } = await api.get<Reports>(NEWEST);
  await page.goto("/hisobotlar");
  const row = history(page).first();
  const file = await saved(page, () => row.getByRole("button", { name: `Yuklab olish: ${report.file_name}` }).click());
  expect([file.name, file.content.length]).toEqual([report.file_name, report.file_size]);
  expect((await api.get<Reports>(NEWEST)).total).toBe(total);

  await row.getByRole("button", { name: `O'chirish: ${report.file_name}` }).click();
  const question = page.getByRole("dialog", { name: "Hisobot o'chirilsinmi?" });
  await expect(question).toContainText(`«${report.file_name}»`);
  await expect(question.getByRole("button", { name: "Bekor qilish" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(question).toHaveCount(0);
  expect((await api.get<Reports>(NEWEST)).total).toBe(total);

  await row.getByRole("button", { name: `O'chirish: ${report.file_name}` }).click();
  await question.getByRole("button", { name: "O'chirish" }).click();
  await expect(page.getByText("Hisobot o'chirildi.")).toBeVisible();
  await expect(question).toHaveCount(0);
  const { items } = await api.get<Reports>("/api/reports?page_size=100");
  expect(items.some(({ id }) => id === report.id)).toBe(false);
});

test("a report that is gone is explained, and the list is read again", async ({ page }) => {
  const api = await signIn(page, "admin");
  const { last_day: last } = await api.get<Schemas["Meta"]>("/api/meta");
  if (!last) throw new Error("the demo database has no data");
  // No other test reports about this day: an older file of the same name would move up from the second page of the list.
  const day = new Date(Date.parse(last) - 7 * 86_400_000).toISOString().slice(0, 10);
  const report = await api.post<Schemas["ReportOut"]>("/api/reports", { kind: "daily_pdf", day });
  await page.goto("/hisobotlar");
  const remove = page.getByRole("button", { name: `O'chirish: ${report.file_name}` });
  await expect(remove.first()).toBeVisible();
  const before = await remove.count();
  await api.delete(`/api/reports/${report.id}`); // meanwhile, by somebody else
  await remove.first().click();
  await page.getByRole("dialog").getByRole("button", { name: "O'chirish" }).click();
  await expect(page.getByText("Hisobot topilmadi: u o'chirilgan bo'lishi mumkin.")).toBeVisible();
  await expect(remove).toHaveCount(before - 1);
});

test("a manager downloads but does not delete; an operator has no reports", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { last_day: day } = await api.get<Schemas["Meta"]>("/api/meta");
  await api.post("/api/reports", { kind: "daily_pdf", day });
  await page.goto("/hisobotlar");
  await expect(history(page).first().getByRole("button", { name: /^Yuklab olish/ })).toBeVisible();
  await expect(page.getByRole("button", { name: /^O'chirish/ })).toHaveCount(0);

  await signIn(page, "operator");
  await page.goto("/hisobotlar");
  await expect(page.getByRole("heading", { name: "Bu sahifaga ruxsat yo'q" })).toBeVisible();
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  /** A shelf as it looks after some work: every kind of document once, for the last whole day, week and month. */
  function orders(last: string) {
    const [year, month, day] = [Number(last.slice(0, 4)), Number(last.slice(5, 7)), Number(last.slice(8))];
    const date = (monthNumber: number, dayNumber: number) =>
      new Date(Date.UTC(year, monthNumber - 1, dayNumber)).toISOString().slice(0, 10);
    const sunday = day - (new Date(Date.UTC(year, month - 1, day)).getUTCDay() || 7);
    const before = date(month - 1, 1);
    const week = { from: date(month, sunday - 6), to: date(month, sunday) };
    return [
      { kind: "monthly_xlsx", from: before, to: date(month, 0) },
      { kind: "tabel_docx", year: Number(before.slice(0, 4)), month: Number(before.slice(5, 7)), district_id: [11] },
      { kind: "matching_xlsx", ...week, result: "check" },
      { kind: "weekly_xlsx", ...week },
      { kind: "daily_pdf", day: date(month, day - 1) },
    ];
  }

  for (const [colorScheme, suffix] of [["light", ""], ["dark", "-qorongi"]] as const) {
    test(`10 hisobotlar${suffix}`, async ({ page }) => {
      test.skip(colorScheme === "dark" && !isPhone(), "one dark picture is enough");
      await page.emulateMedia({ colorScheme });
      const api = await signIn(page, "admin");
      const { last_day } = await api.get<Schemas["Meta"]>("/api/meta");
      if ((await api.get<Reports>("/api/reports?kind=tabel_docx")).total === 0) {
        for (const order of orders(last_day ?? "")) await api.post("/api/reports", order);
      }
      await page.goto("/hisobotlar");
      await expect(history(page).first()).toBeVisible();
      await saveScreenshot(page, `10-hisobotlar${suffix}`);
      if (colorScheme === "dark" || !isPhone()) return;

      await page.getByRole("heading", { name: "Oldingi hisobotlar" }).evaluate((title) => {
        window.scrollTo({ top: title.getBoundingClientRect().top + window.scrollY - 70 });
      });
      await saveScreenshot(page, "10-hisobotlar-oldingi");
    });
  }
});
