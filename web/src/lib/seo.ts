// schema.org builders shared by the page-level +Head files (TZ §17).
import type { Article, FaqItem, ProductVariant } from "./api";
import { LOCALES, localizedPath, type Locale } from "./locale";

export const SITE_URL = ((import.meta.env.PUBLIC_SITE_URL as string | undefined) ?? "https://megafertil.uz").replace(/\/$/, "");

// The square brand mark (public/logo-512.png, rendered from public/favicon.svg by
// scripts/icons.mjs). Organization and publisher logos use it; og:image stays the photo.
export const LOGO_URL = `${SITE_URL}/logo-512.png`;

const OG_LOCALE: Record<Locale, string> = { uz: "uz_UZ", ru: "ru_RU" };

/** og:locale for the page and og:locale:alternate for every other site locale. */
export function ogLocales(locale: Locale): { locale: string; alternates: string[] } {
  return { locale: OG_LOCALE[locale], alternates: LOCALES.filter((code) => code !== locale).map((code) => OG_LOCALE[code]) };
}

export function absolute(path: string, locale: Locale): string {
  return `${SITE_URL}${localizedPath(path, locale)}`;
}

export function organizationLd(maker: string, phone: string): Record<string, unknown> {
  return {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: maker,
    url: SITE_URL,
    logo: LOGO_URL,
    ...(phone ? { contactPoint: [{ "@type": "ContactPoint", telephone: phone, contactType: "customer service" }] } : {}),
  };
}

export function productLd(
  name: string,
  description: string,
  variants: ProductVariant[],
  currency: string,
  locale: Locale,
): Record<string, unknown> {
  // Offers only for packs with a public price: nothing invented (rule 7).
  const priced = variants.filter((v) => v.price !== null);
  return {
    "@context": "https://schema.org",
    "@type": "Product",
    name,
    description,
    image: [`${SITE_URL}/img/product/megafertil-180-front.webp`, `${SITE_URL}/img/product/megafertil-180-lifestyle.webp`],
    brand: { "@type": "Brand", name: "MegaFertil" },
    url: absolute("/megafertil", locale),
    ...(priced.length
      ? {
          offers: priced.map((v) => ({
            "@type": "Offer",
            name: v.title,
            price: v.price,
            priceCurrency: currency,
            availability: "https://schema.org/InStock",
            url: `${absolute("/order", locale)}?variant=${v.id}`,
          })),
        }
      : {}),
  };
}

export function faqLd(items: FaqItem[]): Record<string, unknown> {
  return {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: items.map((item) => ({
      "@type": "Question",
      name: item.question,
      acceptedAnswer: { "@type": "Answer", text: item.answer },
    })),
  };
}

export function articleLd(article: Article, locale: Locale, maker: string): Record<string, unknown> {
  return {
    "@context": "https://schema.org",
    "@type": "Article",
    headline: article.title,
    description: article.meta_description || article.lead,
    datePublished: article.published_at,
    inLanguage: locale,
    ...(article.cover ? { image: [`${SITE_URL}${article.cover}`] } : {}),
    ...(article.author ? { author: { "@type": "Person", name: article.author } } : {}),
    publisher: { "@type": "Organization", name: maker, logo: { "@type": "ImageObject", url: LOGO_URL } },
    mainEntityOfPage: absolute(`/articles/${article.slug}`, locale),
  };
}

export function breadcrumbLd(items: { name: string; path: string }[], locale: Locale): Record<string, unknown> {
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: items.map((item, i) => ({
      "@type": "ListItem",
      position: i + 1,
      name: item.name,
      item: absolute(item.path, locale),
    })),
  };
}

export interface SitemapEntry {
  /** Locale-free path, e.g. "/megafertil" or "/articles/<slug>". */
  path: string;
  locale: Locale;
  lastmod?: string;
}

const xmlEscape = (value: string) =>
  value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&apos;");

/**
 * sitemap.xml with hreflang alternates (xhtml:link) on every URL. A page's alternates
 * are the locales it is listed in, so an article published in one language never
 * points at the other; x-default is the Uzbek URL, as in +Head.
 */
export function sitemapXml(siteUrl: string, entries: SitemapEntry[]): string {
  const base = siteUrl.replace(/\/$/, "");
  const url = (path: string, locale: Locale) => xmlEscape(`${base}${localizedPath(path, locale)}`);
  const listed = new Map<string, Set<Locale>>();
  for (const e of entries) listed.set(e.path, new Set([...(listed.get(e.path) ?? []), e.locale]));
  const link = (hreflang: string, href: string) => `    <xhtml:link rel="alternate" hreflang="${hreflang}" href="${href}"/>`;
  const blocks = entries.map((entry) => {
    const present = LOCALES.filter((code) => listed.get(entry.path)?.has(code));
    return [
      "  <url>",
      `    <loc>${url(entry.path, entry.locale)}</loc>`,
      ...(entry.lastmod ? [`    <lastmod>${xmlEscape(entry.lastmod.slice(0, 10))}</lastmod>`] : []),
      ...present.map((code) => link(code, url(entry.path, code))),
      ...(present.includes("uz") ? [link("x-default", url(entry.path, "uz"))] : []),
      "  </url>",
    ].join("\n");
  });
  return [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ...blocks,
    "</urlset>",
    "",
  ].join("\n");
}
