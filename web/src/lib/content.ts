// Server-side content bundles shared by the +data hooks (SSR from CRM_INTERNAL_URL).
// Every fetch degrades to an empty value so an admin outage never 500s the site.
import { query, type Article, type ArticleSummary, type FaqItem, type Page, type Product, type Review, type SiteSettings } from "./api";
import type { Locale } from "./locale";
import { serverFetch, serverFetchOr } from "./server";

export const EMPTY_SETTINGS: SiteSettings = {
  brand_name: "MegaFertil",
  phone: "",
  telegram: "",
  delivery_text: "",
  order_note: "",
  currency: "UZS",
};

export const EMPTY_PRODUCT: Product = { name: "Mega Fertile Premium", sections: [], blocks: [], variants: [], media: [] };

export const loadSettings = (lang: Locale) => serverFetchOr<SiteSettings>(`/content/settings?lang=${lang}`, EMPTY_SETTINGS);
export const loadProduct = (lang: Locale) => serverFetchOr<Product>(`/content/product?lang=${lang}`, EMPTY_PRODUCT);
export const loadFaq = (lang: Locale) => serverFetchOr<FaqItem[]>(`/content/faq?lang=${lang}`, []);
export const loadReviews = (lang: Locale) => serverFetchOr<Review[]>(`/content/reviews?lang=${lang}`, []);

export const ARTICLE_CATEGORIES = [
  "male",
  "female",
  "preparation",
  "lifestyle",
  "nutrition",
  "sleep",
  "stress",
  "activity",
  "questions",
  "expert",
  "video",
] as const;
export type ArticleCategory = (typeof ARTICLE_CATEGORIES)[number];

export function isArticleCategory(value: unknown): value is ArticleCategory {
  return typeof value === "string" && (ARTICLE_CATEGORIES as readonly string[]).includes(value);
}

export const ARTICLES_PAGE_SIZE = 12;

export const loadArticles = (lang: Locale, category: ArticleCategory | null, page: number) =>
  serverFetchOr<Page<ArticleSummary>>(
    `/content/articles${query({ lang, category: category ?? undefined, page, page_size: ARTICLES_PAGE_SIZE })}`,
    { items: [], total: 0, page: 1, page_size: ARTICLES_PAGE_SIZE },
  );

/** null when the article is not published in this language (the page renders 404). */
export async function loadArticle(lang: Locale, slug: string): Promise<Article | null> {
  try {
    return await serverFetch<Article>(`/content/articles/${encodeURIComponent(slug)}${query({ lang })}`);
  } catch {
    return null;
  }
}
