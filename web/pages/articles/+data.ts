import type { PageContextServer } from "vike/types";
import type { ArticleSummary, Page } from "#src/lib/api";
import { isArticleCategory, loadArticles, type ArticleCategory } from "#src/lib/content";
import type { Locale } from "#src/lib/locale";

export type Data = { page: Page<ArticleSummary>; category: ArticleCategory | null };

export async function data(pageContext: PageContextServer): Promise<Data> {
  const lang = (pageContext.locale ?? "uz") as Locale;
  const search = pageContext.urlParsed.search;
  const category = isArticleCategory(search.category) ? search.category : null;
  const pageNumber = Math.max(1, Number.parseInt(search.page ?? "1", 10) || 1);
  return { page: await loadArticles(lang, category, pageNumber), category };
}
