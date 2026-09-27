import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import Head from "../../pages/+Head";
import type { Article, ProductVariant } from "./api";
import { formatDate } from "./format";
import {
  LOGO_URL,
  SITE_URL,
  articleLd,
  breadcrumbLd,
  faqLd,
  ogLocales,
  organizationLd,
  productLd,
  sitemapXml,
  type SitemapEntry,
} from "./seo";

// +Head reads the page through Vike's hook; the tests hand it a plain object. The
// stylesheet URLs are Vite asset imports, empty without the Vike build.
const pageContext = vi.hoisted(() => ({ current: {} as Record<string, unknown> }));
vi.mock("vike-react/usePageContext", () => ({ usePageContext: () => pageContext.current }));
vi.mock("#src/fonts.css?url", () => ({ default: "/fonts.css" }));
vi.mock("#src/styles.css?url", () => ({ default: "/styles.css" }));

const PUBLIC = join(dirname(fileURLToPath(import.meta.url)), "../../public"); // a string: jsdom replaces the global URL

const variants: ProductVariant[] = [
  { id: 1, sku: "MF-180", title: "180", capsules: 180, price: 1250000, old_price: null },
  { id: 2, sku: "MF-45", title: "45", capsules: 45, price: null, old_price: null },
];

const article: Article = {
  slug: "s",
  title: "T",
  lead: "L",
  category: "expert",
  cover: "",
  published_at: "2026-09-20T10:00:00Z",
  body_html: "",
  author: "",
  meta_description: "",
};

describe("structured data", () => {
  it("Product carries offers only for packs with a public price", () => {
    const ld = productLd("Mega Fertile Premium", "d", variants, "UZS", "ru") as { offers?: { price: number; url: string }[] };
    expect(ld.offers).toHaveLength(1);
    expect(ld.offers?.[0]).toMatchObject({ price: 1250000, url: expect.stringContaining("/ru/order?variant=1") });
    expect(productLd("x", "d", [variants[1]!], "UZS", "uz")).not.toHaveProperty("offers");
  });

  it("FAQPage, Article and BreadcrumbList use localised absolute URLs", () => {
    expect((faqLd([{ id: 1, question: "Q", answer: "A" }]) as { mainEntity: unknown[] }).mainEntity).toHaveLength(1);
    const ld = articleLd(article, "uz", "Perfect Pharma") as { mainEntityOfPage: string; description: string };
    expect(ld.mainEntityOfPage).toMatch(/\/articles\/s$/);
    expect(ld.description).toBe("L");
    expect(ld).not.toHaveProperty("author");
    const crumbs = breadcrumbLd([{ name: "A", path: "/" }, { name: "B", path: "/articles" }], "ru") as { itemListElement: { item: string }[] };
    expect(crumbs.itemListElement[1]?.item).toMatch(/\/ru\/articles$/);
  });

  it("the Organization logo is the square logo asset, never the lifestyle og:image", () => {
    expect(LOGO_URL).toBe(`${SITE_URL}/logo-512.png`);
    expect(organizationLd("Perfect Pharma", "")).toMatchObject({ "@type": "Organization", logo: LOGO_URL });
    const publisher = (articleLd(article, "ru", "Perfect Pharma") as { publisher: { logo: { url: string } } }).publisher;
    expect(publisher.logo.url).toBe(LOGO_URL);
    expect(JSON.stringify([organizationLd("P", "+998"), articleLd(article, "uz", "P")])).not.toContain("og.jpg");
  });
});

describe("Open Graph locales", () => {
  it("names the page locale and the other one as og:locale:alternate", () => {
    expect(ogLocales("uz")).toEqual({ locale: "uz_UZ", alternates: ["ru_RU"] });
    expect(ogLocales("ru")).toEqual({ locale: "ru_RU", alternates: ["uz_UZ"] });
  });
});

describe("+Head", () => {
  const render = (locale: "uz" | "ru", urlPathname: string) => {
    pageContext.current = { locale, urlPathname, settings: { phone: "" }, data: {} };
    return renderToStaticMarkup(createElement(Head));
  };

  it.each([
    ["uz", "/megafertil", "https://megafertil.uz/megafertil", "uz_UZ", "ru_RU"],
    ["ru", "/megafertil", "https://megafertil.uz/ru/megafertil", "ru_RU", "uz_UZ"],
    ["uz", "/", "https://megafertil.uz/", "uz_UZ", "ru_RU"],
    ["ru", "/", "https://megafertil.uz/ru", "ru_RU", "uz_UZ"],
  ] as const)("%s %s: og:locale:alternate, logo, icons; canonical and hreflang unchanged", (locale, path, canonical, own, other) => {
    const html = render(locale, path);
    expect(html).toContain(`<link rel="canonical" href="${canonical}"/>`);
    expect(html).toContain(`<link rel="alternate" hrefLang="uz" href="https://megafertil.uz${path}"/>`);
    expect(html).toContain(`<link rel="alternate" hrefLang="ru" href="https://megafertil.uz${path === "/" ? "/ru" : `/ru${path}`}"/>`);
    expect(html).toContain(`<link rel="alternate" hrefLang="x-default" href="https://megafertil.uz${path}"/>`);
    expect(html).toContain(`<meta property="og:locale" content="${own}"/>`);
    expect(html).toContain(`<meta property="og:locale:alternate" content="${other}"/>`);
    expect(html.match(/og:locale:alternate/g)).toHaveLength(1);
    expect(html).toContain('<meta property="og:image" content="https://megafertil.uz/img/og.jpg"/>');
    expect(html).toContain('"logo":"https://megafertil.uz/logo-512.png"');
    expect(html).toContain('<link rel="icon" href="/favicon.ico" sizes="32x32"/>');
    expect(html).toContain('<link rel="icon" href="/favicon.svg" type="image/svg+xml"/>');
    expect(html).toContain('<link rel="apple-touch-icon" href="/apple-touch-icon.png"/>');
  });
});

describe("sitemap.xml", () => {
  const entries: SitemapEntry[] = [
    { path: "/", locale: "uz" },
    { path: "/", locale: "ru" },
    { path: "/megafertil", locale: "uz" },
    { path: "/megafertil", locale: "ru" },
    { path: "/articles/both", locale: "uz", lastmod: "2026-09-24T08:00:00Z" },
    { path: "/articles/ru-only", locale: "ru", lastmod: "2026-09-25T08:00:00Z" },
    { path: "/articles/both", locale: "ru", lastmod: "2026-09-24T08:00:00Z" },
  ];
  const xml = sitemapXml("https://example.uz", entries);
  const blocks = [...xml.matchAll(/<url>([\s\S]*?)<\/url>/g)].map((m) => m[1]!);
  const block = (loc: string) => blocks.find((b) => b.includes(`<loc>${loc}</loc>`)) ?? "";
  const link = (lang: string, href: string) => `<xhtml:link rel="alternate" hreflang="${lang}" href="${href}"/>`;

  it("keeps every URL, in the order given, and declares the xhtml namespace", () => {
    expect(xml.startsWith('<?xml version="1.0" encoding="UTF-8"?>\n')).toBe(true);
    expect(xml).toContain('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">');
    expect([...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1])).toEqual([
      "https://example.uz/",
      "https://example.uz/ru",
      "https://example.uz/megafertil",
      "https://example.uz/ru/megafertil",
      "https://example.uz/articles/both",
      "https://example.uz/ru/articles/ru-only",
      "https://example.uz/ru/articles/both",
    ]);
    expect(block("https://example.uz/ru/articles/both")).toContain("<lastmod>2026-09-24</lastmod>");
    expect(block("https://example.uz/ru")).not.toContain("<lastmod>");
  });

  it("gives every URL of a page present in both locales the uz, ru and x-default alternates", () => {
    for (const loc of ["https://example.uz/megafertil", "https://example.uz/ru/megafertil"]) {
      const b = block(loc);
      expect(b).toContain(link("uz", "https://example.uz/megafertil"));
      expect(b).toContain(link("ru", "https://example.uz/ru/megafertil"));
      expect(b).toContain(link("x-default", "https://example.uz/megafertil"));
    }
    expect(block("https://example.uz/ru")).toContain(link("ru", "https://example.uz/ru"));
    expect(block("https://example.uz/ru/articles/both")).toContain(link("uz", "https://example.uz/articles/both"));
  });

  it("never points an alternate at a locale the page does not exist in", () => {
    const b = block("https://example.uz/ru/articles/ru-only");
    expect(b).toContain(link("ru", "https://example.uz/ru/articles/ru-only"));
    expect(b).not.toContain('hreflang="uz"');
    expect(b).not.toContain('hreflang="x-default"');
  });

  it("escapes XML special characters in URLs", () => {
    expect(sitemapXml("https://example.uz", [{ path: "/a&b", locale: "uz" }])).toContain("<loc>https://example.uz/a&amp;b</loc>");
  });
});

describe("icon and logo assets (generated from public/favicon.svg by scripts/icons.mjs)", () => {
  const publicFile = (name: string) => readFileSync(join(PUBLIC, name));
  const PNG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  const pngSize = (png: Buffer) => {
    expect(png.subarray(0, 8).equals(PNG)).toBe(true);
    return [png.readUInt32BE(16), png.readUInt32BE(20)];
  };

  it("logo-512.png and apple-touch-icon.png are square PNGs of the right size", () => {
    expect(pngSize(publicFile("logo-512.png"))).toEqual([512, 512]);
    expect(pngSize(publicFile("apple-touch-icon.png"))).toEqual([180, 180]);
  });

  it("favicon.ico is an ICO container of 16, 32 and 48 px PNG images", () => {
    const ico = publicFile("favicon.ico");
    expect([ico.readUInt16LE(0), ico.readUInt16LE(2), ico.readUInt16LE(4)]).toEqual([0, 1, 3]);
    const sizes = [0, 1, 2].map((i) => {
      const entry = 6 + i * 16;
      const [w, h, bytes, offset] = [ico[entry]!, ico[entry + 1]!, ico.readUInt32LE(entry + 8), ico.readUInt32LE(entry + 12)];
      expect(offset + bytes).toBeLessThanOrEqual(ico.length);
      expect(pngSize(ico.subarray(offset, offset + bytes))).toEqual([w, h]);
      return w;
    });
    expect(sizes).toEqual([16, 32, 48]);
  });
});

describe("formatDate", () => {
  it("is deterministic per language and tolerant of bad input", () => {
    expect(formatDate("2026-09-20T10:00:00Z", "uz")).toBe("20 sentabr 2026");
    expect(formatDate("2026-01-05T00:00:00Z", "ru")).toBe("5 января 2026");
    expect(formatDate("nope", "ru")).toBe("");
  });
});
