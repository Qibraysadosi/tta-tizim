import { expect, type Page, test } from "@playwright/test";
import { MockApi } from "./support/mock-api";
import { NOW, saveScreenshot } from "./support/screenshot";

const THEMES = [
  ["light", "yorug"],
  ["dark", "qorongi"],
] as const;

const isPhone = () => test.info().project.name === "phone";

/** Anything the browser complains about, for example a chart that breaks the content policy. */
function collectErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" && !message.text().startsWith("Failed to load resource")) errors.push(message.text());
  });
  return errors;
}

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(NOW);
});

test("01 kirish", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await MockApi.install(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Panelga kirish" })).toBeVisible();
  await saveScreenshot(page, "01-kirish");
});

for (const [colorScheme, name] of THEMES) {
  test(`00 qobiq, ${name}`, async ({ page }) => {
    await page.emulateMedia({ colorScheme });
    await MockApi.install(page, { hasSession: true, isLoading: true, now: NOW });
    await page.goto("/voronka?period=30d&course_id=1&course_id=3&district_id=0");
    await expect(page.getByText("Vaucher ro'yxati: 9 kundan beri yangilanmagan.")).toBeVisible();
    await saveScreenshot(page, `00-qobiq-${name}`);

    if (isPhone()) {
      await page.getByRole("button", { name: /^Filtr,/ }).click();
      await page.getByRole("button", { name: /^Tuman/ }).click();
    } else {
      await page.getByRole("button", { name: /^30 kun/ }).click();
    }
    await saveScreenshot(page, `00-filtrlar-${name}`);
    await page.keyboard.press("Escape");

    if (isPhone()) {
      await page.getByRole("button", { name: "Yana" }).click();
      await saveScreenshot(page, `00-menyu-${name}`);
      await page.keyboard.press("Escape");
    }
    await page.getByRole("button", { name: /^Profil/ }).click();
    await saveScreenshot(page, `00-profil-${name}`);
  });

  test(`00 komponentlar, ${name}`, async ({ page }) => {
    const errors = collectErrors(page);
    await page.emulateMedia({ colorScheme });
    await MockApi.install(page);
    await page.goto("/dev/ui");
    await expect(page.locator(".recharts-surface")).toHaveCount(5);
    // In a picture of the whole page the fixed menu would cover something in the middle.
    await page.locator("nav.fixed").evaluate((menu) => (menu.style.display = "none"));
    await saveScreenshot(page, `00-komponentlar-${name}`, { fullPage: true, scale: "css" });
    expect(errors).toEqual([]);
  });
}
