import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import vike from "vike/plugin";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Vike renders the marketing pages at build time (prerender) and the article pages at
// request time through the Hono server in +server.ts. The dev server proxies /api to
// the CRM so the browser sees one origin (session cookies are not used on the public
// site, but relative URLs keep the build environment-agnostic).
export default defineConfig({
  plugins: [vike(), react(), tailwindcss()],
  resolve: {
    alias: {
      "#src": fileURLToPath(new URL("./src", import.meta.url)),
      "@fonts": fileURLToPath(new URL("./node_modules/@fontsource-variable/manrope/files", import.meta.url)),
    },
  },
  server: {
    port: 5174,
    proxy: {
      "/api": { target: process.env.CRM_PROXY_TARGET ?? "http://localhost:8010", changeOrigin: false },
    },
  },
  // no data: URIs — the CSP allows fonts and scripts from self only, so every asset is a file
  build: { sourcemap: false, assetsInlineLimit: 0 },
});
