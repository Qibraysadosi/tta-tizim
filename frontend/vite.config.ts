import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: { port: 5173, proxy: { "/api": backend } },
  preview: {
    port: 4173,
    proxy: { "/api": backend },
    // As strict as the policy that backend/app/main.py sends, so that browser tests notice a violation.
    headers: { "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'" },
  },
  build: { target: "es2021", sourcemap: false },
  test: {
    environment: "jsdom",
    // Lets tokens.test.ts read the real stylesheet; otherwise Vitest replaces CSS files with empty text.
    css: true,
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ["src/test-setup.ts"],
    restoreMocks: true,
  },
});
