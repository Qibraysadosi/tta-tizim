/** What the tests of the first pages (home, leads, operators) look at in the same way. */
import { expect, type Locator, type Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { type DemoApi, isPhone } from "./demo";

type Schemas = components["schemas"];

const DAY = 86_400_000;

/** "1 284 ta lid" -> 1284. For counts only: a decimal comma would be read as nothing. */
export const numberIn = (text: string) => Number(text.replace(/\D/g, ""));

/** How many leads the open list says it has; an empty one says so in words. */
export async function countLeads(page: Page): Promise<number> {
  const line = page.getByText(/^[\d\s]+ ta (lid|kartochka)$/);
  const nothing = page.getByRole("heading", { name: /(hech narsa|lid|kartochka) yo'q/ });
  await expect(line.or(nothing)).toBeVisible();
  return (await nothing.count()) > 0 ? 0 : numberIn(await line.innerText());
}

/** The rows of a list: blocks on a phone, lines of a table on a computer. */
export const rowsOf = (page: Page, name: string) =>
  isPhone()
    ? page.getByRole("list", { name, exact: true }).getByRole("listitem")
    : page.getByRole("table", { name, exact: true }).locator("tbody tr");

/** A tap on the row, on a computer not on its link but anywhere else. */
export const openRow = (row: Locator) => (isPhone() ? row.getByRole("link") : row.locator("td").nth(1)).click();

/**
 * The days before the last one with data, whatever today is. They are over, so their numbers stay the same during a
 * test; those of today grow while it runs.
 */
export async function pastDays(api: DemoApi, days: number) {
  const { last_day: last } = await api.get<Schemas["Meta"]>("/api/meta");
  if (!last) throw new Error("the demo database has no leads");
  const before = (count: number) => new Date(Date.parse(last) - count * DAY).toISOString().slice(0, 10);
  const range = `from=${before(days)}&to=${before(1)}`;
  return { address: `period=custom&${range}`, query: range };
}

/** Tables that are wider than their place: the last columns are cut off until somebody thinks of scrolling. */
export const cutTables = (page: Page) =>
  page
    .getByRole("main")
    .getByRole("region")
    .evaluateAll((all) => all.filter((one) => one.scrollWidth > one.clientWidth).map((one) => one.ariaLabel));

/** On the narrowest phone nothing sticks out sideways, and everything to tap is large enough for a thumb. */
export async function expectFitsNarrowPhone(page: Page): Promise<void> {
  await page.setViewportSize({ width: 360, height: 640 });
  // Charts take the new width a moment later than everything else
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(360);
  const small = await page.evaluate(() =>
    [...document.querySelectorAll("main a, main button, main select, main input:not([type=radio], [type=checkbox])")]
      .map((element) => ({ text: element.textContent || element.ariaLabel, box: element.getBoundingClientRect() }))
      .filter(({ box }) => box.width > 0 && box.height < 44)
      .map(({ text, box }) => `${text ?? ""}: ${Math.round(box.width)}x${Math.round(box.height)}`),
  );
  expect(small).toEqual([]);
}
