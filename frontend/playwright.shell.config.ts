import { defineConfig, devices } from "@playwright/test";

/**
 * Tests of the interface alone: `npm run e2e:shell`. The API is mocked inside the browser, so neither a backend nor
 * a database is needed. A production build is made in a folder of its own and served only while the tests run.
 */
const PORT = 4317;
const OUT = "node_modules/.cache/e2e-dist";

export default defineConfig({
  testDir: "./e2e",
  testMatch: "shell.spec.ts",
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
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
  webServer: {
    command: `npx vite build --logLevel warn --outDir ${OUT} --emptyOutDir && npx vite preview --outDir ${OUT} --host 127.0.0.1 --port ${PORT} --strictPort`,
    port: PORT,
    timeout: 120_000,
  },
});
