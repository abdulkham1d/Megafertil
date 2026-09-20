/// <reference types="vitest/config" />
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server: the SPA is served by Vite and /api is proxied to the CRM, so the
// browser sees one origin (session cookie + CSRF work without CORS). The Host header
// is left untouched on purpose: Django's CSRF origin check compares it with Origin.
const crmTarget = process.env.CRM_PROXY_TARGET ?? "http://localhost:8010";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { "@fonts": fileURLToPath(new URL("./node_modules/@fontsource-variable/manrope/files", import.meta.url)) },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: crmTarget, changeOrigin: false },
    },
  },
  build: { sourcemap: false },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    css: false,
  },
});
