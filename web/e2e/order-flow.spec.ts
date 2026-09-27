// Order form on the compose stack (phone viewport): preselected pack from the URL,
// quantity, contact, region, address → Order in the CRM → thank-you.
import { expect, test, type Locator } from "@playwright/test";
import { openPage } from "./helpers/site";

const PHONE = process.env.E2E_TEST_PHONE ?? "+998900000001";

/** Opacity as painted: the element's own times every ancestor's (computed opacity is not inherited). */
const paintedOpacity = (el: Element) => {
  let opacity = 1;
  for (let node: Element | null = el; node; node = node.parentElement) opacity *= Number(getComputedStyle(node).opacity);
  return opacity;
};

async function expectPainted(part: Locator, what: string) {
  await expect(part, what).toBeVisible();
  expect(await part.evaluate(paintedOpacity), `${what}: painted opacity`).toBe(1);
}

test("order: pack from URL → form → thank-you", async ({ page }) => {
  await page.goto("/ru/order?variant=2&utm_source=e2e&utm_campaign=order");
  const form = page.getByTestId("order-form");
  await expect(form.locator('[role="radio"][data-value="2"]')).toHaveAttribute("aria-checked", "true");
  await form.getByRole("button", { name: "Больше" }).click();
  await form.getByLabel("Ваше имя").fill("E2E Заказ");
  await form.getByLabel("Ваш телефон").fill(PHONE);
  await form.getByLabel("Регион").selectOption("tashkent_city");
  await form.getByLabel("Район / город").fill("Юнусабад");
  await form.getByLabel("Адрес").fill("ул. Тестовая, 1");
  await form.getByRole("checkbox").check();
  await page.screenshot({ path: "e2e-shots/order-form.png", fullPage: true });
  await form.getByTestId("order-submit").click();
  await expect(page.getByTestId("order-thanks")).toBeVisible({ timeout: 15_000 });
  await page.screenshot({ path: "e2e-shots/order-thanks.png", fullPage: true });
});

test("pages render on a phone: home, product, faq", async ({ page, request }) => {
  for (const [path, name] of [
    ["/", "home"],
    ["/megafertil", "product"],
    ["/faq", "faq"],
    ["/ru/megafertil", "product-ru"],
  ] as const) {
    await page.goto(path);
    await expect(page.locator("h1")).toBeVisible();
    await page.screenshot({ path: `e2e-shots/${name}.png`, fullPage: true });
  }
  await page.goto("/ru/megafertil");
  await expect(page.getByTestId("packs")).toBeVisible();
  await expect(page.getByTestId("faq").getByTestId("faq-item")).toHaveCount(6);
  // Reviews follow the data: the page shows exactly what the public API serves (verified
  // reviews only; seed_demo_content adds one sample) and no section while there is none,
  // so neither a placeholder nor an unverified review can appear.
  const served = await request.get("/api/public/content/reviews?lang=ru");
  expect(served.ok()).toBe(true);
  const reviews = (await served.json()) as { text: string }[];
  const section = page.locator("#reviews");
  await expect(section).toHaveCount(reviews.length > 0 ? 1 : 0);
  await expect(section.getByRole("listitem")).toHaveCount(reviews.length);
  for (const review of reviews) await expect(section).toContainText(review.text);
});

test("content centre and SEO surface: articles list, sitemap, robots, JSON-LD", async ({ page, request }) => {
  const robots = await request.get("/robots.txt");
  expect(await robots.text()).toMatch(/Sitemap: https?:\/\/.+\/sitemap\.xml/);
  const sitemap = await request.get("/sitemap.xml");
  expect(await sitemap.text()).toContain("/ru/megafertil</loc>");
  const missing = await request.get("/articles/does-not-exist");
  expect(missing.status()).toBe(404);

  await page.goto("/ru/articles");
  await expect(page.locator("h1")).toHaveText("Полезные статьи");
  await expect(page.getByRole("link", { name: "Экспертные статьи" })).toBeVisible();

  await page.goto("/ru/megafertil");
  const ld = await page.locator('script[type="application/ld+json"]').allTextContents();
  const types = ld.map((s) => (JSON.parse(s) as { "@type": string })["@type"]);
  expect(types).toEqual(expect.arrayContaining(["Organization", "Product", "BreadcrumbList"]));
  await expect(page.locator('link[rel="alternate"][hreflang="uz"]')).toHaveCount(1);
});

// Plan step SEO-1: requests only (no page is opened, so nothing reaches the funnel), so
// `--grep "GET only"` is safe against any server.
test.describe("SEO assets (GET only)", () => {
  test("sitemap: every URL carries xhtml:link alternates, uz and ru for the static pages", async ({ request }) => {
    const res = await request.get("/sitemap.xml");
    expect(res.ok()).toBe(true);
    const xml = await res.text();
    expect(xml).toContain('xmlns:xhtml="http://www.w3.org/1999/xhtml"');
    const blocks = [...xml.matchAll(/<url>([\s\S]*?)<\/url>/g)].map((m) => m[1]!);
    expect(blocks.length).toBeGreaterThanOrEqual(12);
    for (const block of blocks) expect(block, block).toMatch(/<xhtml:link rel="alternate" hreflang="(uz|ru)" href="https?:\/\/[^"]+"\/>/);
    const pathOf = (url: string | undefined) => (url ? new URL(url).pathname : undefined);
    const byPath = new Map(blocks.map((b) => [pathOf(b.match(/<loc>([^<]+)<\/loc>/)?.[1]), b]));
    const alternate = (block: string, lang: string) => pathOf(block.match(new RegExp(`hreflang="${lang}" href="([^"]+)"`))?.[1]);
    for (const [uz, ru] of [["/", "/ru"], ["/megafertil", "/ru/megafertil"], ["/test", "/ru/test"]]) {
      for (const own of [uz, ru]) {
        const block = byPath.get(own) ?? "";
        expect(block, `${own} is listed`).not.toBe("");
        expect([alternate(block, "uz"), alternate(block, "ru"), alternate(block, "x-default")], own).toEqual([uz, ru, uz]);
      }
    }
  });

  for (const [path, type] of [
    ["/favicon.ico", /^image\/(x-icon|vnd\.microsoft\.icon)/],
    ["/apple-touch-icon.png", /^image\/png/],
    ["/logo-512.png", /^image\/png/],
  ] as const) {
    test(`${path} is served`, async ({ request }) => {
      const res = await request.get(path);
      expect(res.status()).toBe(200);
      expect(res.headers()["content-type"]).toMatch(type);
    });
  }
});

// Light / dark: the OS preference applies without a cookie, the toggle overrides it, and
// the choice survives a reload because the server renders it (no flash, no inline script).
test("theme: follows the OS, the switch wins and is remembered", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/ru");
  // the page repaints on the frame after the tokens change, so poll rather than read once
  const paper = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  const DARK = "rgb(20, 18, 28)";
  const LIGHT = "rgb(246, 243, 236)";
  await expect.poll(paper).toBe(DARK);
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", /.*/);

  await page.getByTestId("theme-toggle").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect.poll(paper).toBe(LIGHT);

  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  expect(await paper()).toBe(LIGHT); // server-rendered: light from the first paint, no flash

  await page.emulateMedia({ colorScheme: "light" });
  await page.getByTestId("theme-toggle").click();
  await page.reload();
  expect(await paper()).toBe(DARK);
});

// Plan step HERO-SSR: the server HTML alone carries the hero. With JavaScript off (or the
// motion chunk still loading) the lead, the CTA row and the product facts are painted, and
// the primary CTA is an ordinary link that works.
test.describe("hero without JavaScript", () => {
  test.use({ javaScriptEnabled: false });

  for (const [prefix, locale] of [["", "uz"], ["/ru", "ru"]] as const) {
    for (const [path, name] of [["/", "home"], ["/megafertil", "product"]] as const) {
      test(`${name} (${locale}): lead, both CTAs and facts are painted, the primary CTA opens its page`, async ({ page }) => {
        await page.goto(path === "/" ? prefix || "/" : `${prefix}${path}`);
        const hero = page.locator("main section").first();
        await expectPainted(hero.locator(".lead"), "lead");
        const primary = hero.locator("a.btn-primary");
        const row = primary.locator("xpath=..");
        const ctas = await row.locator("a").all();
        expect(ctas.length, "CTA row links").toBeGreaterThanOrEqual(2);
        for (const cta of ctas) await expectPainted(cta, `CTA ${await cta.getAttribute("href")}`);
        if (name === "product") {
          await expectPainted(hero.locator("dl"), "facts");
          await expect(hero.locator("dl dd")).toHaveCount(3);
        }
        const target = await primary.getAttribute("href");
        expect(target).toMatch(new RegExp(`^${prefix}/(test|order)$`));
        await primary.click();
        await expect(page).toHaveURL(new RegExp(`${target}$`));
        await expect(page.locator("h1")).toBeVisible();
      });
    }
  }
});

// The stagger is kept for a page entered from inside the site: after a client-side
// navigation the product hero fades in and ends fully painted. Reads only: openPage
// answers every non-GET public API call and silences sendBeacon, so no funnel rows land.
test.describe("hero after a client-side navigation", () => {
  test.use({ reducedMotion: "no-preference" });

  test("home → product through the hero link: the product hero ends painted", async ({ page, baseURL }) => {
    await openPage(page, baseURL, "/ru", "light");
    await page.evaluate(() => Object.assign(window, { heroSsrMarker: true }));
    await page.locator("main section").first().locator('a[href="/ru/megafertil"]').click();
    await expect(page).toHaveURL(/\/ru\/megafertil$/);
    expect(await page.evaluate(() => "heroSsrMarker" in window), "no full reload").toBe(true);
    const hero = page.locator("main section").first();
    for (const part of [hero.locator(".lead"), hero.locator("a.btn-primary"), hero.locator("dl")]) {
      await expect.poll(() => part.evaluate(paintedOpacity)).toBe(1);
    }
  });
});
