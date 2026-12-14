import { defineConfig } from "@playwright/test";

const live = process.env.E2E_MODE === "demo";
const admin = process.env.E2E_MODE === "admin";
const port = live ? 8088 : admin ? 5174 : 5173;
export default defineConfig({
  testDir: "./tests/e2e",
  testMatch: live ? "demo.spec.mjs" : admin ? "admin.spec.mjs" : "student.spec.mjs",
  workers: 1,
  timeout: live ? 90_000 : 30_000,
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://127.0.0.1:" + port,
    channel: process.env.E2E_BROWSER_CHANNEL || undefined,
    trace: "off"
  }
});
