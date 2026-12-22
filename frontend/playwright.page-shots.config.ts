import { defineConfig } from "@playwright/test";
import pages from "./playwright.config";

/** Pictures of the pages for docs/skrinshotlar, with synthetic data from the demo server: `npm run e2e:page-shots`. */
export default defineConfig({ ...pages, testMatch: "*.shots.ts" });
