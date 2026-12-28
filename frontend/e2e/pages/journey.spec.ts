/**
 * The way of the owner from the first page to the last (TZ 5.2): sign in → upload the channel → the figure on the
 * home page → are they in the voucher system → the Excel file → the attendance sheet in Word.
 */
import { readFile } from "node:fs/promises";
import type { Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { DemoApi, expect, PASSWORD, test } from "../support/demo";
import { numberIn, rowsOf } from "../support/leads";

type Schemas = components["schemas"];

const TASHKENT = 5 * 3_600_000;
const seed = Date.now() % 100_000_000;

/** Telegram Desktop's export of the demo channel with one new card for each of these names. */
function channelExport(names: readonly string[]) {
  const messages = names.map((name, index) => {
    const sent = Date.now() - (names.length - index) * 1000;
    const phone = `00 ${String(seed + index).padStart(7, "0").slice(-7)}`;
    const text = `Ism: ${name}\nTelefon raqami: ${phone}\nYoshi: 24\ntumani: Chilonzor\nkurs: Massaj`;
    return {
      id: 100_000_000 + seed + index,
      type: "message",
      date: new Date(sent + TASHKENT).toISOString().slice(0, 19),
      date_unixtime: String(Math.floor(sent / 1000)),
      from: "TA lidlar (sintetik)",
      from_id: "channel1000000001",
      text,
      text_entities: [{ type: "plain", text }],
    };
  });
  const chat = { name: "TA lidlar (sintetik)", type: "private_channel", id: 1000000001, messages };
  return { name: "result.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(chat), "utf-8") };
}

/** Signs in as a person does; the panel's own token is then used to compare the screen with the API. */
async function signInByForm(page: Page): Promise<DemoApi> {
  await page.goto("/");
  await page.getByLabel("Login").fill("admin");
  await page.getByLabel("Parol", { exact: true }).fill(PASSWORD);
  const [answer] = await Promise.all([
    page.waitForResponse((response) => new URL(response.url()).pathname === "/api/auth/login"),
    page.getByRole("button", { name: "Kirish" }).click(),
  ]);
  const { access_token: token } = (await answer.json()) as { access_token: string };
  return new DemoApi(page, token);
}

/** A tap on the button and the archive (.xlsx or .docx) that the browser saves. */
async function savedArchive(page: Page, button: string) {
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: button }).click()]);
  const content = await readFile(await download.path());
  expect(content.subarray(0, 4)).toEqual(Buffer.from("PK\u0003\u0004"));
  return { name: download.suggestedFilename(), content };
}

test("from signing in to the Word file of the attendance", async ({ page }) => {
  test.slow();
  const api = await signInByForm(page);
  await expect(page.getByRole("heading", { name: "Bosh sahifa" })).toBeVisible();

  // Somebody who is in the voucher system, under another phone, and two people whom nobody knows
  const known = await api.get<Schemas["MatchPage"]>("/api/matching?rule=Q1&page_size=1");
  const registered = known.items[0]?.match?.citizen?.full_name.split(" ").slice(0, 2).join(" ");
  if (!registered) throw new Error("the demo database has no lead that is in the voucher system");
  const strangers = ["Zuhrobov Xolmirza", "Zuhrobova Oyxumor"];
  const day = new Date(Date.now() + TASHKENT).toISOString().slice(0, 10);
  const today = () => api.get<Schemas["LeadPage"]>(`/api/leads?from=${day}&to=${day}&page_size=1`);
  const before = (await today()).total;

  await page.goto("/import");
  await page.locator('input[type="file"]').first().setInputFiles(channelExport([registered, ...strangers]));
  await expect(page.getByRole("heading", { name: "Lidlar yangilandi" })).toBeVisible({ timeout: 60_000 });
  const batch = await api.get<Schemas["ImportBatchOut"]>(`/api/imports/${new URL(page.url()).pathname.split("/").at(-1)}`);
  expect(batch).toMatchObject({ kind: "telegram", status: "done", rows_new: 3, rows_error: 0 });

  // Cards of the demo channel that are dated later today keep arriving: the figure gets another chance to agree
  await expect(async () => {
    await page.goto("/");
    const tile = page.getByRole("main").getByRole("link", { name: /^Bugungi lidlar/ });
    const shown = numberIn(await tile.locator("p").nth(1).innerText());
    expect(shown).toBe((await today()).total);
    expect(shown).toBeGreaterThanOrEqual(before + 3);
  }).toPass({ timeout: 40_000 });

  for (const [name, answer] of [[registered, "Bor"], ...strangers.map((name) => [name, "Yo'q"])] as const) {
    await page.goto(`/vaucher?period=today&q=${encodeURIComponent(name)}`);
    await expect(rowsOf(page, "Lidlar").first()).toContainText(answer);
  }
  await page.goto("/vaucher?period=today");
  await expect(rowsOf(page, "Lidlar").first()).toBeVisible();
  const table = await savedArchive(page, "Excel");
  expect(table.name).toMatch(/^Vaucher solishtirish .+\.xlsx$/);
  expect(table.content.includes("xl/workbook.xml")).toBe(true);

  await page.goto("/tabel");
  const sheet = await savedArchive(page, "Word yuklab olish");
  expect(sheet.name).toMatch(/^Davomat tabeli .+\.docx$/);
  expect(sheet.content.includes("word/document.xml")).toBe(true);
});
