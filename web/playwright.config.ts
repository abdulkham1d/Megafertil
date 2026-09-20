import { defineConfig } from "@playwright/test";

// Smoke against the compose stack (web service on WEB_PORT, default 8081) or the dev
// server. Mobile viewport by default: the TZ is phone-first.
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  retries: 0,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8081",
    browserName: "chromium",
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
    reducedMotion: "reduce", // Reveal renders content immediately, so full-page screenshots are complete
    screenshot: "only-on-failure",
  },
  outputDir: "test-results",
});
