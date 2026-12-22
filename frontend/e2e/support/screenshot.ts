import { fileURLToPath } from "node:url";
import { type Page, type PageScreenshotOptions, test } from "@playwright/test";

const FOLDER = fileURLToPath(new URL("../../../docs/skrinshotlar/", import.meta.url));

/** The moment every picture is taken at: 22 December 2026, 09:41 in Tashkent. */
export const NOW = new Date("2026-12-22T04:41:00Z");

/**
 * Saves docs/skrinshotlar/<name>-telefon.png or -kompyuter.png, depending on the Playwright project.
 * `name` starts with the number of the page in TZ 4.8 ("03-lidlar"); 00 is the shell itself.
 */
export async function saveScreenshot(page: Page, name: string, options: PageScreenshotOptions = {}) {
  const device = test.info().project.name === "phone" ? "telefon" : "kompyuter";
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: `${FOLDER}${name}-${device}.png`, animations: "disabled", ...options });
}
