import type { PageContextServer } from "vike/types";
import type { ProductVariant, SiteSettings } from "#src/lib/api";
import { loadProduct, loadSettings } from "#src/lib/content";
import type { Locale } from "#src/lib/locale";

export type Data = { variants: ProductVariant[]; settings: SiteSettings; initialVariantId: number | null };

export async function data(pageContext: PageContextServer): Promise<Data> {
  const lang = (pageContext.locale ?? "uz") as Locale;
  const [product, settings] = await Promise.all([loadProduct(lang), loadSettings(lang)]);
  const wanted = Number(pageContext.urlParsed.search.variant);
  const initialVariantId = product.variants.some((v) => v.id === wanted) ? wanted : null;
  return { variants: product.variants, settings, initialVariantId };
}
