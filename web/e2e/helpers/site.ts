// Page matrix and in-page probes for the layout guard (e2e/layout.spec.ts, plan step Q0).
// The probes run inside the browser (page.evaluate), so they use DOM APIs only and no
// imports. "Visible" means rendered (checkVisibility) and bigger than the 1px sr-only box;
// opacity is ignored, because the hero stagger fades in content that is already laid out.
import type { Page } from "@playwright/test";
import { localizedPath, type Locale } from "../../src/lib/locale";

export type { Locale };
export type Theme = "light" | "dark";

export interface Viewport {
  name: string;
  width: number;
  height: number;
  mobile: boolean;
}

export interface SitePage {
  name: string;
  /** Logical (uz) path; the ru twin is /ru + path. */
  path: string;
}

export const LOCALES: readonly Locale[] = ["uz", "ru"];
export const THEMES: readonly Theme[] = ["light", "dark"];

export const PHONES: readonly Viewport[] = [
  { name: "360", width: 360, height: 740, mobile: true },
  { name: "390", width: 390, height: 844, mobile: true },
];
export const DESKTOPS: readonly Viewport[] = [
  { name: "1280", width: 1280, height: 800, mobile: false },
  { name: "1440", width: 1440, height: 900, mobile: false },
];
export const VIEWPORTS: readonly Viewport[] = [...PHONES, ...DESKTOPS];

/** Every public route with a fixed URL (web/pages); article pages are reached from /articles. */
export const PAGES: readonly SitePage[] = [
  { name: "home", path: "/" },
  { name: "megafertil", path: "/megafertil" },
  { name: "test", path: "/test" },
  { name: "order", path: "/order" },
  { name: "consultation", path: "/consultation" },
  { name: "faq", path: "/faq" },
  { name: "articles", path: "/articles" },
];

export const urlFor = (path: string, locale: Locale) => localizedPath(path, locale);

/**
 * Open a page in a theme. The theme travels as the site's own cookie, so the server
 * renders <html data-theme> the way a returning visitor gets it. The guard reads pages and
 * writes no rows: navigator.sendBeacon (the pagehide flush, which a route does not catch)
 * is a no-op, and every non-GET request to the public API is answered here.
 */
export async function openPage(page: Page, baseURL: string | undefined, url: string, theme: Theme): Promise<void> {
  const origin = baseURL ?? "http://localhost:8081";
  await page.context().addCookies([{ name: "theme", value: theme, url: origin }]);
  await page.context().addInitScript(() => {
    Object.defineProperty(navigator, "sendBeacon", { value: () => true, configurable: true });
  });
  await page.context().route("**/api/public/**", (route) =>
    route.request().method() === "GET" ? route.continue() : route.fulfill({ status: 204, body: "" }),
  );
  await page.goto(url, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
}

// ---- probes (run in the page) -------------------------------------------------------

export interface Offender {
  what: string;
  text: string;
  detail: string;
}

/** documentElement.scrollWidth against the layout viewport. */
export function probeOverflow(): { scrollWidth: number; innerWidth: number } {
  return { scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth };
}

/** Headings, buttons and header links whose text runs out of their own box. */
export function probeClippedText(): Offender[] {
  const shown = (el: Element) => {
    const rect = el.getBoundingClientRect();
    return el.checkVisibility() && rect.width > 1 && rect.height > 1;
  };
  const targets = document.querySelectorAll<HTMLElement>("h1, h2, h3, .btn, .btn-primary, .btn-secondary, .btn-ghost, header a");
  return [...targets]
    .filter((el) => shown(el) && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1)
    .map((el) => ({
      what: el.tagName.toLowerCase() + (el.className ? `.${String(el.className).split(/\s+/)[0]}` : ""),
      text: (el.textContent ?? "").trim().slice(0, 60),
      detail: `scrollWidth ${el.scrollWidth} > clientWidth ${el.clientWidth}`,
    }));
}

/** Desktop nav: lines per link (distinct line boxes of its text) and the header height. */
export function probeDesktopNav(): { headerHeight: number; links: { text: string; lines: number }[] } {
  const header = document.querySelector("header");
  const links = [...document.querySelectorAll<HTMLElement>('header nav[aria-label="Main"] a')].filter((a) => a.checkVisibility());
  return {
    headerHeight: header ? Math.round(header.getBoundingClientRect().height) : 0,
    links: links.map((a) => {
      const range = document.createRange();
      range.selectNodeContents(a);
      const tops = new Set([...range.getClientRects()].filter((r) => r.width > 0).map((r) => Math.round(r.top)));
      return { text: (a.textContent ?? "").trim(), lines: tops.size };
    }),
  };
}

/** Where the first visible link to each logical path sits inside <main>, or null. */
export function probeCtaBoxes(paths: string[]): Record<string, { top: number; bottom: number; left: number; right: number } | null> {
  const logical = (href: string) => {
    const path = new URL(href, location.href).pathname.replace(/^\/ru(?=\/|$)/, "") || "/";
    return path.replace(/\/+$/, "") || "/";
  };
  const links = [...document.querySelectorAll<HTMLAnchorElement>("main a[href]")].filter((a) => {
    const rect = a.getBoundingClientRect();
    return a.checkVisibility() && rect.width > 1 && rect.height > 1;
  });
  return Object.fromEntries(
    paths.map((path) => {
      const link = links.find((a) => logical(a.href) === path);
      if (!link) return [path, null];
      const r = link.getBoundingClientRect();
      return [path, { top: r.top, bottom: r.bottom, left: r.left, right: r.right }];
    }),
  );
}

/** The hero (first section in <main>): its text elements, and those after the CTA row. */
export function probeHeroStack(): { texts: string[]; afterCta: string[]; hasCta: boolean } {
  const hero = document.querySelector("main section");
  if (!hero) return { texts: [], afterCta: [], hasCta: false };
  const textElements = [...hero.querySelectorAll<HTMLElement>("*")].filter((el) => {
    const own = [...el.childNodes].some((n) => n.nodeType === Node.TEXT_NODE && (n.textContent ?? "").trim() !== "");
    const rect = el.getBoundingClientRect();
    return own && el.checkVisibility() && rect.width > 1 && rect.height > 1;
  });
  const cta = hero.querySelector<HTMLElement>(".btn-primary");
  const row = cta?.parentElement ?? null;
  const afterCta = row
    ? textElements.filter((el) => !row.contains(el) && Boolean(row.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING))
    : [];
  const label = (el: HTMLElement) => (el.textContent ?? "").trim().slice(0, 60);
  return { texts: textElements.map(label), afterCta: afterCta.map(label), hasCta: Boolean(cta) };
}

export interface VisibleText {
  text: string;
  /** All direct text of the parent element: React splits `Q{n}` into "Q" and "72" nodes. */
  own: string;
  verbatim: boolean;
  parent: string;
}

/**
 * Visible text nodes of the page, with whether they sit inside [data-verbatim] (client or
 * legal text that is never edited) and the text of their parent element.
 */
export function probeVisibleText(): VisibleText[] {
  const out: VisibleText[] = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const text = node.textContent ?? "";
    const parent = node.parentElement;
    if (!parent || text.trim() === "" || parent.closest("script, style, noscript, template")) continue;
    const rect = parent.getBoundingClientRect();
    if (!parent.checkVisibility() || rect.width <= 1 || rect.height <= 1) continue;
    const own = [...parent.childNodes].filter((n) => n.nodeType === Node.TEXT_NODE).map((n) => n.textContent ?? "").join("");
    out.push({ text, own, verbatim: Boolean(parent.closest("[data-verbatim]")), parent: (parent.textContent ?? "").trim() });
  }
  return out;
}

/** h2 headings whose nearest visible text before them is a bare two-digit number ("01"). */
export function probeNumberEyebrows(): string[] {
  const nodes: { node: Text; parent: HTMLElement }[] = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode() as Text | null; node; node = walker.nextNode() as Text | null) {
    const parent = node.parentElement;
    if (!parent || (node.textContent ?? "").trim() === "" || parent.closest("script, style, noscript, template")) continue;
    const rect = parent.getBoundingClientRect();
    if (parent.checkVisibility() && rect.width > 1 && rect.height > 1) nodes.push({ node, parent });
  }
  const offenders: string[] = [];
  for (const h2 of document.querySelectorAll("main h2")) {
    const first = nodes.findIndex(({ node }) => h2.contains(node));
    const before = first > 0 ? nodes[first - 1] : undefined;
    if (before && /^\d{2}$/.test((before.parent.textContent ?? "").trim())) {
      offenders.push(`${(before.parent.textContent ?? "").trim()} before «${(h2.textContent ?? "").trim().slice(0, 50)}»`);
    }
  }
  return offenders;
}

/** Uppercase + letter-spaced labels outside [data-wordmark], and the number of sections. */
export function probeMicroLabels(): { labels: string[]; sections: number } {
  const labels = [...document.body.querySelectorAll<HTMLElement>("*")].filter((el) => {
    const own = [...el.childNodes].some((n) => n.nodeType === Node.TEXT_NODE && (n.textContent ?? "").trim() !== "");
    if (!own || el.closest("[data-wordmark], script, style, noscript, template")) return false;
    const rect = el.getBoundingClientRect();
    if (!el.checkVisibility() || rect.width <= 1 || rect.height <= 1) return false;
    const style = getComputedStyle(el);
    return style.textTransform === "uppercase" && (parseFloat(style.letterSpacing) || 0) > 0;
  });
  const sections = [...document.querySelectorAll("main section")].filter((s) => s.checkVisibility()).length;
  return { labels: labels.map((el) => (el.textContent ?? "").trim().slice(0, 40)), sections };
}

/** Every element id on the page. */
export function probeIds(): string[] {
  return [...document.querySelectorAll("[id]")].map((el) => el.id);
}
