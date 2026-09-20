import type { PageContextServer } from "vike/types";
import type { FaqItem } from "#src/lib/api";
import { loadFaq } from "#src/lib/content";
import type { Locale } from "#src/lib/locale";

export type Data = { faq: FaqItem[] };

export async function data(pageContext: PageContextServer): Promise<Data> {
  const lang = (pageContext.locale ?? "uz") as Locale;
  return { faq: await loadFaq(lang) };
}
