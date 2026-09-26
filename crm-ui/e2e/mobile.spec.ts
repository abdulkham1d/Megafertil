// Phone layout check (owner feedback 2026-09-24): at 390x844 no page of the consultant
// UI may scroll sideways, in light and in dark. Checks the login page, logs in as admin
// through the API (the password never goes into a form field, so a failure snapshot of
// the page cannot record it) and walks KB list -> the first KB entry -> calls -> the
// first call, asserting
//   document.documentElement.scrollWidth <= window.innerWidth + 1
// (and that the browser did not zoom out to make that true) on each, that the phone
// markup (cards, stacked turns) is the one shown, that every control takes taps from at
// least 40x40px and that no field placeholder is cut (review 2026-09-25). The desktop
// keyboard hint of the KB entry stays hidden at 390px with and without touch emulation,
// and the call's intake facts carry Russian labels (final phone QA 2026-09-25).
// Environment:
//   E2E_ADMIN_PASSWORD (infra/.env DEMO_ADMIN_PASSWORD), E2E_BASE_URL (default :8080)
//   E2E_SHOTS_DIR  where the full-page screenshots go (default test-results/mobile)
//   E2E_KB         a KB entry number to open instead of the first card in the list
//   E2E_CALL       a call id to open instead of the first one in the list
import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD;
const SHOTS = process.env.E2E_SHOTS_DIR ?? "test-results/mobile";
const KB = process.env.E2E_KB;
const CALL = process.env.E2E_CALL;

test.skip(!ADMIN_PASSWORD, "set E2E_ADMIN_PASSWORD (infra/.env DEMO_ADMIN_PASSWORD)");

const PHONE = { width: 390, height: 844 };

test.use({
  viewport: PHONE,
  isMobile: true,
  hasTouch: true,
  reducedMotion: "reduce",
});

/**
 * Fails with the elements that stick out on the right, so a regression names its culprit.
 * With mobile emulation Chrome zooms a too-wide page out to fit and window.innerWidth
 * grows with it, so innerWidth alone would pass a broken page: the layout viewport
 * (clientWidth, the 390px of width=device-width) is checked as well.
 */
async function expectNoSideScroll(page: Page, name: string) {
  const report = await page.evaluate(() => {
    const layoutWidth = document.documentElement.clientWidth;
    const offenders: string[] = [];
    for (const el of Array.from(document.body.querySelectorAll<HTMLElement>("*"))) {
      const right = el.getBoundingClientRect().right;
      if (right > layoutWidth + 1 && offenders.length < 8) {
        const cls = typeof el.className === "string" && el.className ? `.${el.className.split(" ").join(".")}` : "";
        offenders.push(`${el.tagName.toLowerCase()}${cls} right=${Math.round(right)}`);
      }
    }
    return {
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
      layoutWidth,
      offenders,
    };
  });
  const why = `${name}: page ${report.scrollWidth}px, window ${report.innerWidth}px, layout ${report.layoutWidth}px; ${report.offenders.join(", ")}`;
  expect(report.innerWidth, why).toBeLessThanOrEqual(PHONE.width + 1);
  expect(report.scrollWidth, why).toBeLessThanOrEqual(report.innerWidth + 1);
  expect(report.scrollWidth, why).toBeLessThanOrEqual(report.layoutWidth + 1);
}

/**
 * Every visible control takes taps from at least 40x40px. Measured where the tap lands,
 * not by the box: from the centre of each control, elementFromPoint walks outwards while
 * it still returns the control, so a small link with an invisible hit area (::after)
 * counts that area, and an overlapping neighbour shortens it.
 */
async function expectTapTargets(page: Page, name: string) {
  const small = await page.evaluate(() => {
    const MIN = 40;
    const selector = "a[href], button, input:not([type=hidden]), select, summary";
    const lands = (el: Element, x: number, y: number) => {
      const at = document.elementFromPoint(x, y);
      return at !== null && (at === el || el.contains(at));
    };
    const reach = (el: Element, x: number, y: number, dx: number, dy: number) => {
      let n = 0;
      while (n < MIN && lands(el, x + dx * (n + 1), y + dy * (n + 1))) n += 1;
      return n;
    };
    const out: string[] = [];
    for (const el of Array.from(document.querySelectorAll<HTMLElement>(selector))) {
      if (el.getClientRects().length === 0 || el.closest(".sr-only")) continue;
      el.scrollIntoView({ block: "center", inline: "center" });
      const box = el.getBoundingClientRect();
      const x = Math.round(box.left + box.width / 2);
      const y = Math.round(box.top + box.height / 2);
      if (!lands(el, x, y)) {
        out.push(`${el.tagName.toLowerCase()} "${el.textContent?.trim() ?? ""}" is covered`);
        continue;
      }
      const tall = reach(el, x, y, 0, -1) + reach(el, x, y, 0, 1) + 1;
      const wide = reach(el, x, y, -1, 0) + reach(el, x, y, 1, 0) + 1;
      if (tall < MIN || wide < MIN) {
        const label = el.textContent?.trim() || el.getAttribute("aria-label") || el.id;
        out.push(`${el.tagName.toLowerCase()}.${el.className} "${label}" ${wide}x${tall}`);
      }
    }
    window.scrollTo(0, 0);
    return out;
  });
  expect(small, `${name}: tap targets under 40px`).toEqual([]);
}

/** Each field's placeholder fits the field (measured in the field's own font). */
async function expectPlaceholdersFit(page: Page, name: string) {
  await page.evaluate(() => document.fonts.ready);
  const cut = await page.evaluate(() => {
    const ctx = document.createElement("canvas").getContext("2d");
    if (!ctx) return ["no canvas"];
    const out: string[] = [];
    for (const input of Array.from(document.querySelectorAll<HTMLInputElement>("input[placeholder]"))) {
      if (input.getClientRects().length === 0) continue;
      const style = getComputedStyle(input);
      ctx.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
      const text = ctx.measureText(input.placeholder).width;
      const room = input.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
      if (text > room) out.push(`"${input.placeholder}" ${Math.ceil(text)}px in ${Math.floor(room)}px`);
    }
    return out;
  });
  expect(cut, `${name}: placeholders cut`).toEqual([]);
}

/** Session login through the page's own request context, so the page shares the cookie. */
async function apiLogin(page: Page) {
  await page.request.get("/api/ui/auth/me");
  const cookies = await page.context().cookies();
  const token = cookies.find((c) => c.name === "csrftoken")?.value ?? "";
  const r = await page.request.post("/api/ui/auth/login", {
    data: { username: ADMIN, password: ADMIN_PASSWORD },
    headers: { "X-CSRFToken": token },
  });
  expect(r.ok(), `login ${ADMIN}: ${r.status()}`).toBeTruthy();
}

/** The brand and the nav each keep to one line in the phone header. */
async function expectCompactHeader(page: Page) {
  const brandLines = await page.locator(".brand").evaluate((el) => {
    const lineHeight = parseFloat(getComputedStyle(el).lineHeight);
    return Math.round(el.getBoundingClientRect().height / lineHeight);
  });
  expect(brandLines).toBe(1);
  const nav = page.locator(".topbar .nav");
  const links = await nav.locator("a").evaluateAll((els) => els.map((el) => el.getBoundingClientRect().top));
  expect(new Set(links.map(Math.round)).size).toBe(1);
}

/** The intake facts the agent asks for (agent/rules/routing.yaml required_facts). */
const INTAKE_KEYS = [
  "planning",
  "age_female",
  "age_male",
  "months_trying",
  "previous_pregnancies",
  "diagnoses",
  "tests_done",
  "under_care",
  "ivf_planned",
];

/** Intake facts show Russian labels, not the schema keys (the key stays in data-key). */
async function expectIntakeLabelled(page: Page) {
  const labels = await page.locator('[data-testid="intake"] dt').allTextContents();
  expect(labels.filter((label) => INTAKE_KEYS.includes(label.trim())), "intake shows schema keys").toEqual([]);
  const planning = page.locator('[data-testid="intake"] [data-key="planning"] dt');
  if ((await planning.count()) > 0) await expect(planning).toHaveText("Кто планирует");
  const months = page.locator('[data-testid="intake"] [data-key="months_trying"] dd');
  if ((await months.count()) > 0) await expect(months).toHaveText(/^\d+ мес\.$/);
}

/** Opens E2E_KB, or the first entry of the list. */
async function openKbEntry(page: Page) {
  if (KB) {
    await page.goto(`/kb/${KB}`);
  } else {
    await page.goto("/kb");
    await page.getByTestId("kb-cards").locator("li").first().getByRole("link").first().click();
  }
  await expect(page.getByTestId("entry-title")).toBeVisible();
}

// A narrow desktop window (or a capture tool) reports a mouse, not a touch screen: the
// keyboard hint is hidden by width alone there, and still shown on a wide screen.
test.describe("phone width without touch", () => {
  test.use({ isMobile: false, hasTouch: false });

  test("the KB entry hides the keyboard hint at 390px and shows it at 1280px", async ({ page }) => {
    await apiLogin(page);
    await openKbEntry(page);
    expect(await page.evaluate(() => matchMedia("(pointer: coarse)").matches)).toBe(false);
    await expect(page.locator(".kbd-hint")).toBeHidden();
    await expectNoSideScroll(page, "KB entry, no touch");

    await page.setViewportSize({ width: 1280, height: 900 });
    await expect(page.locator(".kbd-hint")).toBeVisible();
  });
});

for (const scheme of ["light", "dark"] as const) {
  test.describe(`phone, ${scheme} theme`, () => {
    test.use({ colorScheme: scheme });

    test("login, KB list, KB entry, calls and a call page fit the screen", async ({ page }) => {
      const shot = (name: string) => page.screenshot({ path: `${SHOTS}/${scheme}-${name}.png`, fullPage: true });

      await page.goto("/login");
      await expect(page.getByLabel("Логин")).toBeVisible();
      await expectNoSideScroll(page, "login");
      await expectTapTargets(page, "login");
      await shot("01-login");

      await apiLogin(page);
      await page.goto("/kb");
      await expect(page.getByTestId("current-user")).toContainText(ADMIN);
      const kbCards = page.getByTestId("kb-cards");
      await expect(kbCards.locator("li").first()).toBeVisible();
      await expect(page.getByTestId("kb-table")).toHaveCount(0);
      await expectCompactHeader(page);
      await expectNoSideScroll(page, "KB list");
      await expect(page.getByLabel("Поиск")).toBeVisible();
      await expectPlaceholdersFit(page, "KB list");
      await expectTapTargets(page, "KB list");
      await shot("02-kb-list");

      if (KB) await page.goto(`/kb/${KB}`);
      else await kbCards.locator("li").first().getByRole("link").first().click();
      await expect(page.getByTestId("entry-title")).toBeVisible();
      await expect(page.getByTestId("question-ru")).not.toBeEmpty();
      await expect(page.locator(".kbd-hint")).toBeHidden();
      await expectNoSideScroll(page, "KB entry");
      await expectTapTargets(page, "KB entry");
      await shot("03-kb-entry");

      await page.getByRole("link", { name: "Звонки" }).click();
      const callCards = page.getByTestId("calls-cards");
      await expect(callCards.locator("li").first()).toBeVisible();
      await expect(page.getByTestId("calls-table")).toHaveCount(0);
      await expectNoSideScroll(page, "calls list");
      await expectPlaceholdersFit(page, "calls list");
      await expectTapTargets(page, "calls list");
      await shot("04-calls-list");

      if (CALL) await page.goto(`/calls/${CALL}`);
      else await callCards.locator("li").first().getByRole("link").first().click();
      await expect(page.getByTestId("call-title")).toBeVisible();
      const transcript = page.getByTestId("transcript");
      await expect(transcript).toBeVisible();
      await expect(transcript).toHaveAttribute("data-layout", "cards");
      await expectIntakeLabelled(page);
      await expectNoSideScroll(page, "call page");
      await expectTapTargets(page, "call page");
      await shot("05-call-page");

      // the stages open in place without widening the page
      const stages = transcript.locator("details summary").first();
      if ((await stages.count()) > 0) {
        await stages.click();
        await expectNoSideScroll(page, "call page, stages open");
        await expectTapTargets(page, "call page, stages open");
      }
    });
  });
}
