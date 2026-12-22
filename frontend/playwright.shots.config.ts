import { defineConfig } from "@playwright/test";
import shell from "./playwright.shell.config";

/**
 * Pictures for docs/skrinshotlar: `npm run e2e:shots`. A development build is served, because only that one has the
 * component gallery (/dev/ui). Every `*.shots.ts` file takes part.
 */
const PORT = 4318;
const OUT = "node_modules/.cache/shots-dist";

export default defineConfig({
  ...shell,
  testMatch: "*.shots.ts",
  use: { ...shell.use, baseURL: `http://127.0.0.1:${PORT}` },
  webServer: {
    command: `NODE_ENV=development npx vite build --mode development --logLevel warn --outDir ${OUT} --emptyOutDir && npx vite preview --outDir ${OUT} --host 127.0.0.1 --port ${PORT} --strictPort`,
    port: PORT,
    timeout: 120_000,
  },
});
