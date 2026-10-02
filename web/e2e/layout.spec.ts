// Layout guard (plan step Q0, plans/megafertil-finish.md): the redesign rulebook and the
// preservation contract as checks on the live pages, uz + ru, light + dark, at phone
// widths 360 / 390 and desktop widths 1280 / 1440. Run on the compose stack:
//   cd web && npx playwright test --project=layout
// Known failures on the commit the guard was written on are test.fixme, each named with
// the plan step that fixes it; that step removes its fixmes (RF: none left). To see where
// a step stands, run the known failures too:
//   LAYOUT_RUN_FIXME=1 npx playwright test --project=layout --grep "desktop-nav"
import { expect, test, type Page } from "@playwright/test";
import frozen from "./fixtures/frozen.json" with { type: "json" };
import {
  DESKTOPS,
  LOCALES,
  PAGES,
  PHONES,
  THEMES,
  openPage,
  probeClippedText,
  probeCtaBoxes,
  probeDesktopNav,
  probeHeroStack,
  probeIds,
  probeMicroLabels,
  probeNumberEyebrows,
  probeOverflow,
  probeVisibleText,
  urlFor,
  type Locale,
  type Theme,
  type Viewport,
} from "./helpers/site";

/**
 * Known failures on 1a29b08, by the plan step that fixes them (plans/megafertil-finish.md).
 * No check here depends on HERO-SSR (the probes ignore opacity; its no-JS check is its own).
 * A check id is "<check> <page> <locale>[ <width>]"; a matching test is test.fixme.
 */
type Step = "B1" | "R5" | "R6";
const KNOWN: Record<Step, readonly RegExp[]> = {
  // the hero has no order CTA, and the second link and the fact line follow the CTA row
  B1: [/^hero-(ctas|stack) home (uz|ru)$/],
  R5: [
    /^desktop-nav home ru (1280|1440)$/, // three Russian labels wrap to two lines
    /^eyebrow home (uz|ru)$/, // Section's running numbers 01..05
    // the PREMIUM wordmark suffix is the one tracked label; pages without sections allow none
    // until R3 marks it data-wordmark
    /^micro-labels (test|order|consultation|faq|articles) (uz|ru)$/,
  ],
  R6: [
    // own copy and unmarked KB text; on /test the intro's own line only: the guard never opens
    // a question, so the option labels of the approved test YAML ("18–24") are not read here
    /^dash (home|megafertil|test|order) (uz|ru)$/,
  ],
};

/** A KB question number ("Q72"); the coenzyme's name in any case form (Коэнзима Q10) is not one. */
const KB_NUMBER = /(?<!(?:[Кк]оэнзим|[Kk]oenzim|[Cc]oenzyme)\p{L}*\s)\bQ\d{1,3}\b/u;
const RUN_KNOWN = process.env.LAYOUT_RUN_FIXME === "1";
const fails = (step: Step, id: string) => !RUN_KNOWN && KNOWN[step].some((pattern) => pattern.test(id));

const phoneUse = (vp: Viewport, theme: Theme) => ({
  viewport: { width: vp.width, height: vp.height },
  isMobile: true,
  hasTouch: true,
  colorScheme: theme,
});

async function open(page: Page, baseURL: string | undefined, path: string, locale: Locale, theme: Theme = "light") {
  await openPage(page, baseURL, urlFor(path, locale), theme);
}

/** Nothing scrolls sideways (the page) and no h1-h3, button or header link clips its text. */
async function expectFits(page: Page) {
  const { scrollWidth, innerWidth } = await page.evaluate(probeOverflow);
  expect.soft(scrollWidth, `document is ${scrollWidth}px wide in a ${innerWidth}px viewport`).toBeLessThanOrEqual(innerWidth);
  expect.soft(await page.evaluate(probeClippedText), "text wider than its box").toEqual([]);
}

// ---- phones: nothing scrolls sideways, no text runs out of its box -------------------

for (const vp of PHONES) {
  for (const theme of THEMES) {
    test.describe(`${vp.name} ${theme}`, () => {
      test.use(phoneUse(vp, theme));

      for (const locale of LOCALES) {
        for (const { name, path } of PAGES) {
          const where = `${name} ${locale} ${theme} ${vp.name}`;

          test(`fit ${where}: no horizontal scroll, no text out of its box`, async ({ page, baseURL }) => {
            await open(page, baseURL, path, locale, theme);
            await expectFits(page);
          });
        }

        test(`article ${locale} ${theme} ${vp.name}: the first article fits the screen`, async ({ page, baseURL }) => {
          await open(page, baseURL, "/articles", locale, theme);
          const href = await page.locator('main a[href*="/articles/"]').first().getAttribute("href", { timeout: 2_000 }).catch(() => null);
          test.info().annotations.push({ type: "article", description: href ?? "none published: /articles is covered above" });
          if (!href) return;
          await openPage(page, baseURL, href, theme);
          await expectFits(page);
        });
      }
    });
  }
}

// ---- desktop: the nav stays one line per link and the header stays low ---------------

for (const vp of DESKTOPS) {
  test.describe(`${vp.name} desktop`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height }, isMobile: false, hasTouch: false });

    for (const locale of LOCALES) {
      const id = `desktop-nav home ${locale} ${vp.name}`;
      test(`${id}: nav links on one line, header <= 80px`, async ({ page, baseURL }) => {
        test.fixme(fails("R5", id), "R5: the desktop nav moves to xl and fits one line");
        await open(page, baseURL, "/", locale);
        const { headerHeight, links } = await page.evaluate(probeDesktopNav);
        expect(links.map((l) => l.text)).toEqual(frozen.nav.items.map((item) => frozen.nav.labels[locale][item.key as keyof (typeof frozen.nav.labels)["uz"]]));
        expect(links.filter((l) => l.lines !== 1), "nav links that wrap").toEqual([]);
        expect(headerHeight).toBeLessThanOrEqual(80);
      });
    }
  });
}

// ---- first screen on a phone (390x844): both TZ actions, a short hero ----------------

test.describe("390 first screen", () => {
  test.use(phoneUse(PHONES[1]!, "light"));

  for (const locale of LOCALES) {
    const ctas = `hero-ctas home ${locale}`;
    test(`${ctas}: the test CTA and the order CTA are inside the first viewport`, async ({ page, baseURL }) => {
      test.fixme(fails("B1", ctas), "B1: the hero gets the order CTA next to the test CTA");
      await open(page, baseURL, "/", locale);
      const boxes = await page.evaluate(probeCtaBoxes, ["/test", "/order"]);
      const { width, height } = page.viewportSize()!;
      for (const [path, box] of Object.entries(boxes)) {
        expect(box, `no visible link to ${path} in <main>`).not.toBeNull();
        expect(box!.top >= 0 && box!.left >= 0 && box!.bottom <= height && box!.right <= width, `${path} at ${JSON.stringify(box)}`).toBe(true);
      }
    });

    const stack = `hero-stack home ${locale}`;
    test(`${stack}: at most 4 text elements, nothing after the CTA row`, async ({ page, baseURL }) => {
      test.fixme(fails("B1", stack), "B1: the fact line and the second link leave the hero");
      await open(page, baseURL, "/", locale);
      const hero = await page.evaluate(probeHeroStack);
      expect(hero.hasCta, "the hero has a primary CTA").toBe(true);
      expect(hero.texts.length, hero.texts.join(" | ")).toBeLessThanOrEqual(4);
      expect(hero.afterCta).toEqual([]);
    });
  }
});

// ---- copy and structure rules on every page (theme and width do not change them) -----

test.describe("390 page rules", () => {
  test.use(phoneUse(PHONES[1]!, "light"));

  for (const locale of LOCALES) {
    for (const { name, path } of PAGES) {
      const dash = `dash ${name} ${locale}`;
      test(`${dash}: no em / en dash outside [data-verbatim]`, async ({ page, baseURL }) => {
        test.fixme(fails("R6", dash), "R6: own copy without dashes; client and legal text marked data-verbatim");
        await open(page, baseURL, path, locale);
        const found = (await page.evaluate(probeVisibleText)).filter((t) => !t.verbatim && /[\u2013\u2014]/.test(t.text));
        expect(found.map((t) => t.parent.slice(0, 80))).toEqual([]);
      });

      const qnum = `q-number ${name} ${locale}`;
      test(`${qnum}: no KB question number (Q72) in visible text`, async ({ page, baseURL }) => {
        test.fixme(fails("R6", qnum), "R6: the KB chips and the Q-number source line go");
        await open(page, baseURL, path, locale);
        const found = (await page.evaluate(probeVisibleText)).filter((t) => KB_NUMBER.test(t.own));
        expect([...new Set(found.map((t) => t.parent.slice(0, 80)))]).toEqual([]);
      });

      const eyebrow = `eyebrow ${name} ${locale}`;
      test(`${eyebrow}: no running number ("01") right before an h2`, async ({ page, baseURL }) => {
        test.fixme(fails("R5", eyebrow), "R5: Section loses its index eyebrow");
        await open(page, baseURL, path, locale);
        expect(await page.evaluate(probeNumberEyebrows)).toEqual([]);
      });

      const micro = `micro-labels ${name} ${locale}`;
      test(`${micro}: uppercase tracked labels <= one per three sections`, async ({ page, baseURL }) => {
        test.fixme(fails("R5", micro), "R5: micro-labels within the cap; R3 marks the wordmark data-wordmark");
        await open(page, baseURL, path, locale);
        const { labels, sections } = await page.evaluate(probeMicroLabels);
        expect(labels.length, `${sections} sections: ${labels.join(" | ")}`).toBeLessThanOrEqual(Math.ceil(sections / 3));
      });

      test(`anchors ${name} ${locale}: the frozen anchor ids exist`, async ({ page, baseURL }) => {
        await open(page, baseURL, path, locale);
        const ids = new Set(await page.evaluate(probeIds));
        const pending: string[] =
          locale === "uz" ? (frozen.uzPendingAnchors as Record<string, string[]>)[path] ?? [] : [];
        const anchors = frozen.anchors[path as keyof typeof frozen.anchors].filter((id) => !pending.includes(id));
        expect(anchors.filter((id) => !ids.has(id))).toEqual([]);
      });
    }
  }
});
