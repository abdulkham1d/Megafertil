// Lighthouse (mobile, simulated slow 4G) for / and /megafertil against 127.0.0.1 through
// Playwright's Chromium: chrome-launcher cannot spawn a browser on the dev laptop, so the
// Node API attaches to a CDP port instead. Reports land in web/e2e-shots/lighthouse/.
//   LH_DIR=<node_modules that contains lighthouse> node web/scripts/lighthouse.mjs [label]
// LH_DIR defaults to the npx cache dir recorded in docs/DECISIONS.md (2026-09-20).
import { chromium } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const LH_DIR = process.env.LH_DIR ?? "C:/Users/user/AppData/Local/npm-cache/_npx/8003d8991b0d346b/node_modules";
const BASE = (process.env.E2E_BASE_URL ?? "http://127.0.0.1:8081").replace(/\/$/, "");
const PORT = 9222;
const label = process.argv[2] ?? "";
const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "e2e-shots", "lighthouse", label);
mkdirSync(OUT, { recursive: true });

const { default: lighthouse } = await import(pathToFileURL(join(LH_DIR, "lighthouse", "core", "index.js")).href);
const browser = await chromium.launch({ args: [`--remote-debugging-port=${PORT}`] });
try {
  for (const [name, path] of [
    ["home", "/ru"],
    ["megafertil", "/ru/megafertil"],
  ]) {
    const result = await lighthouse(`${BASE}${path}`, { port: PORT, output: ["json", "html"], logLevel: "error", formFactor: "mobile", screenEmulation: { mobile: true, width: 412, height: 823, deviceScaleFactor: 1.75 } });
    const { categories, audits } = result.lhr;
    const scores = Object.fromEntries(Object.entries(categories).map(([k, v]) => [k, Math.round(v.score * 100)]));
    console.log(name, scores, `LCP ${audits["largest-contentful-paint"].displayValue}`, `CLS ${audits["cumulative-layout-shift"].displayValue}`);
    const failing = Object.values(audits).filter((a) => a.score !== null && a.score < 1 && a.scoreDisplayMode === "binary").map((a) => a.id);
    if (failing.length) console.log("  failing:", failing.join(", "));
    writeFileSync(join(OUT, `${name}.json`), result.report[0]);
    writeFileSync(join(OUT, `${name}.html`), result.report[1]);
  }
} finally {
  await browser.close();
}
