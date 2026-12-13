import { defineConfig } from "@playwright/test";

const live = process.env.E2E_MODE === "demo";
export default defineConfig({
  testDir: "./tests/e2e",
  testMatch: live ? "demo.spec.mjs" : "student.spec.mjs",
  workers: 1,
  timeout: live ? 90_000 : 30_000,
  use: {
    baseURL: process.env.E2E_BASE_URL || (live ? "http://127.0.0.1:8088" : "http://127.0.0.1:5173"),
    channel: process.env.E2E_BROWSER_CHANNEL || undefined,
    trace: "off"
  }
});
