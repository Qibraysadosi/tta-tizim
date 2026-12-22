import { defineConfig, devices } from "@playwright/test";
import { BOT_TOKEN } from "./e2e/support/telegram";

/**
 * Tests of the Mini App: `npm run e2e:telegram`. Against the real backend with synthetic data, like `npm run e2e`, but
 * on a server of its own, which knows the token of an invented bot. No call ever leaves this machine.
 */
const PORT = process.env.E2E_TELEGRAM_PORT ?? "8124";
const baseURL = `http://127.0.0.1:${PORT}`;

export default defineConfig({
  testDir: "./e2e",
  testMatch: "telegram.spec.ts",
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
    launchOptions: {
      args: [
        // The internet is out of reach: a call that a test has not foreseen must fail, not arrive.
        "--no-proxy-server",
        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
        // Otherwise Chrome does not let the stand-in for Telegram Web show a page of this machine.
        "--disable-features=LocalNetworkAccessChecks",
      ],
    },
  },
  projects: [
    {
      name: "phone",
      use: { ...devices["Pixel 7"], channel: "chrome", viewport: { width: 390, height: 780 }, deviceScaleFactor: 2 },
    },
  ],
  webServer: {
    command: `sh e2e/serve.sh ${PORT}`,
    env: { TELEGRAM_BOT_TOKEN: BOT_TOKEN },
    url: `${baseURL}/api/health`,
    timeout: 600_000, // the first start fills the database
    reuseExistingServer: !process.env.CI,
  },
});
