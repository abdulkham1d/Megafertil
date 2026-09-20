import type { PageContextServer } from "vike/types";
import type { FaqItem, Product, Review, SiteSettings } from "#src/lib/api";
import { loadFaq, loadProduct, loadReviews, loadSettings } from "#src/lib/content";
import type { Locale } from "#src/lib/locale";

export type Data = { product: Product; faq: FaqItem[]; reviews: Review[]; settings: SiteSettings };

export async function data(pageContext: PageContextServer): Promise<Data> {
  const lang = (pageContext.locale ?? "uz") as Locale;
  const [product, faq, reviews, settings] = await Promise.all([loadProduct(lang), loadFaq(lang), loadReviews(lang), loadSettings(lang)]);
  return { product, faq: faq.slice(0, 4), reviews, settings };
}
