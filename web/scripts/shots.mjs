// Full-page screenshots of every public page at phone (390x844) and desktop (1280x800)
// in uz and ru, for the design audit and before/after comparison.
//   node web/scripts/shots.mjs <label> [dark]   -> web/e2e-shots/<label>/<page>-<lang>-<viewport>.png
// "dark" emulates prefers-color-scheme: dark, which is what an unset theme follows on
// the site, in the consultant UI and in the admin (jazzmin's "auto"); files get -dark.
// Env: E2E_BASE_URL (default http://127.0.0.1:8081). Reduced motion is emulated so
// reveal blocks render immediately. Also captures the CRM UI and the admin when
// E2E_ADMIN_PASSWORD is set (never printed): E2E_CRM_UI_URL (:8080), E2E_CRM_URL (:8010).
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const label = process.argv[2] ?? "audit";
const scheme = process.argv[3] === "dark" ? "dark" : "light";
const suffix = scheme === "dark" ? "-dark" : "";
const BASE = (process.env.E2E_BASE_URL ?? "http://127.0.0.1:8081").replace(/\/$/, "");
const CRM_UI = (process.env.E2E_CRM_UI_URL ?? "http://127.0.0.1:8080").replace(/\/$/, "");
const CRM = (process.env.E2E_CRM_URL ?? "http://127.0.0.1:8010").replace(/\/$/, "");
const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "e2e-shots", label);
mkdirSync(OUT, { recursive: true });

const PAGES = [
  ["home", "/"],
  ["product", "/megafertil"],
  ["test", "/test"],
  ["consultation", "/consultation"],
  ["order", "/order"],
  ["faq", "/faq"],
  ["articles", "/articles"],
];
const VIEWPORTS = { phone: { width: 390, height: 844 }, desktop: { width: 1280, height: 800 } };

const browser = await chromium.launch();
try {
  for (const [vpName, viewport] of Object.entries(VIEWPORTS)) {
    const context = await browser.newContext({ viewport, reducedMotion: "reduce", colorScheme: scheme, isMobile: vpName === "phone" });
    const page = await context.newPage();
    for (const [name, path] of PAGES) {
      for (const lang of ["uz", "ru"]) {
        const url = `${BASE}${lang === "ru" ? "/ru" : ""}${path === "/" && lang === "ru" ? "" : path}`;
        await page.goto(url, { waitUntil: "networkidle" });
        await page.screenshot({ path: join(OUT, `${name}-${lang}-${vpName}${suffix}.png`), fullPage: true });
        if (vpName === "phone") await page.screenshot({ path: join(OUT, `${name}-${lang}-fold${suffix}.png`), fullPage: false });
      }
    }
    await context.close();
  }

  const password = process.env.E2E_ADMIN_PASSWORD;
  if (password) {
    const user = process.env.E2E_ADMIN_USER ?? "admin";
    const context = await browser.newContext({ viewport: VIEWPORTS.desktop, reducedMotion: "reduce", colorScheme: scheme });
    const page = await context.newPage();
    // consultant UI
    await page.goto(`${CRM_UI}/login`, { waitUntil: "networkidle" });
    await page.getByLabel("Логин").fill(user);
    await page.getByLabel("Пароль").fill(password);
    await page.getByRole("button", { name: "Войти" }).click();
    await page.getByTestId("current-user").waitFor({ timeout: 15_000 });
    for (const [name, path] of [
      ["crmui-kb", "/kb"],
      ["crmui-entry", "/kb/79"],
      ["crmui-calls", "/calls"],
      ["crmui-call", "/calls/9"],
    ]) {
      await page.goto(`${CRM_UI}${path}`, { waitUntil: "networkidle" });
      await page.screenshot({ path: join(OUT, `${name}-desktop${suffix}.png`), fullPage: true });
    }
    // admin: the Django session cookie is shared by host, so this is usually already logged in
    await page.goto(`${CRM}/admin/login/`, { waitUntil: "networkidle" });
    if ((await page.locator("input[name=username]").count()) > 0) {
      await page.fill("input[name=username]", user);
      await page.fill("input[name=password]", password);
      await page.click("button[type=submit]");
      await page.waitForLoadState("networkidle");
    }
    for (const [name, path] of [
      ["admin-index", "/admin/"],
      ["admin-leads", "/admin/leads/lead/"],
      ["admin-orders", "/admin/website/order/"],
      ["admin-funnel", "/admin/website/funnelevent/"],
      ["admin-call", "/admin/calls/call/9/change/"],
    ]) {
      await page.goto(`${CRM}${path}`, { waitUntil: "networkidle" });
      await page.screenshot({ path: join(OUT, `${name}-desktop${suffix}.png`), fullPage: true });
    }
    await context.close();
  }
} finally {
  await browser.close();
}
console.log("wrote", OUT);
