// Server-side content bundles shared by the +data hooks (SSR from CRM_INTERNAL_URL).
// Every fetch degrades to an empty value so an admin outage never 500s the site.
import type { FaqItem, Product, Review, SiteSettings } from "./api";
import type { Locale } from "./locale";
import { serverFetchOr } from "./server";

export const EMPTY_SETTINGS: SiteSettings = {
  brand_name: "MegaFertil",
  phone: "",
  telegram: "",
  delivery_text: "",
  order_note: "",
  currency: "UZS",
};

export const EMPTY_PRODUCT: Product = { name: "Mega Fertile Premium", sections: [], variants: [], media: [] };

export const loadSettings = (lang: Locale) => serverFetchOr<SiteSettings>(`/content/settings?lang=${lang}`, EMPTY_SETTINGS);
export const loadProduct = (lang: Locale) => serverFetchOr<Product>(`/content/product?lang=${lang}`, EMPTY_PRODUCT);
export const loadFaq = (lang: Locale) => serverFetchOr<FaqItem[]>(`/content/faq?lang=${lang}`, []);
export const loadReviews = (lang: Locale) => serverFetchOr<Review[]>(`/content/reviews?lang=${lang}`, []);
