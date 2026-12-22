import { defineConfig, devices } from "@playwright/test";

/**
 * Tests of the pages against the real backend with synthetic data: `npm run e2e`. The demo server is started for them
 * (e2e/serve.sh); with E2E_BASE_URL they use one that is already running.
 */
const PORT = process.env.E2E_PORT ?? "8123";
const baseURL = process.env.E2E_BASE_URL ?? `http://127.0.0.1:${PORT}`;

export default defineConfig({
  testDir: "./e2e/pages",
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL,
    channel: "chrome",
    locale: "uz-UZ",
    timezoneId: "Asia/Tashkent",
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "phone",
      use: { ...devices["Pixel 7"], channel: "chrome", viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 },
    },
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"], channel: "chrome", viewport: { width: 1280, height: 800 } },
    },
  ],
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : {
        command: `sh e2e/serve.sh ${PORT}`,
        url: `${baseURL}/api/health`,
        timeout: 600_000, // the first start fills the database
        reuseExistingServer: !process.env.CI,
      },
});
