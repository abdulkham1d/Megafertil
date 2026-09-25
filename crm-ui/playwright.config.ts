import { defineConfig } from "@playwright/test";

// End-to-end smoke against the compose stack (crm-ui service on CRM_UI_PORT, default
// 8080). Credentials come from the environment, never from the repo.
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  retries: 0,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8080",
    browserName: "chromium",
    screenshot: "only-on-failure",
    // No traces: they record the values typed by fill(), and the smoke types the demo
    // passwords into the login form. Failure screenshots mask password fields.
    trace: "off",
  },
  outputDir: "test-results",
});
