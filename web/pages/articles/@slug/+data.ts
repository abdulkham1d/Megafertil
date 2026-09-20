import { render } from "vike/abort";
import type { PageContextServer } from "vike/types";
import type { Article } from "#src/lib/api";
import { loadArticle } from "#src/lib/content";
import type { Locale } from "#src/lib/locale";

export type Data = { article: Article };

export async function data(pageContext: PageContextServer): Promise<Data> {
  const lang = (pageContext.locale ?? "uz") as Locale;
  const article = await loadArticle(lang, pageContext.routeParams.slug ?? "");
  if (!article) throw render(404);
  return { article };
}
