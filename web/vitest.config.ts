import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Component tests run without the Vike plugin: they render components directly.
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "#src": fileURLToPath(new URL("./src", import.meta.url)) } },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}", "pages/**/*.test.{ts,tsx}"],
    css: false,
  },
});
