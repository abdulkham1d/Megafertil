// schema.org builders shared by the page-level +Head files (TZ §17).
import type { Article, FaqItem, ProductVariant } from "./api";
import { localizedPath, type Locale } from "./locale";

export const SITE_URL = ((import.meta.env.PUBLIC_SITE_URL as string | undefined) ?? "https://megafertil.uz").replace(/\/$/, "");

export function absolute(path: string, locale: Locale): string {
  return `${SITE_URL}${localizedPath(path, locale)}`;
}

export function organizationLd(maker: string, phone: string): Record<string, unknown> {
  return {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: maker,
    url: SITE_URL,
    logo: `${SITE_URL}/img/og.jpg`,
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
    publisher: { "@type": "Organization", name: maker, logo: { "@type": "ImageObject", url: `${SITE_URL}/img/og.jpg` } },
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
