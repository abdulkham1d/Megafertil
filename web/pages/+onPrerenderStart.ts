import type { PrerenderContext } from "vike/types";
import { DEFAULT_LOCALE, LOCALES, localizedPath } from "#src/lib/locale";

// One HTML per locale: "/test" -> "/test" (uz) and "/ru/test".
export function onPrerenderStart(prerenderContext: PrerenderContext) {
  const pageContexts: PrerenderContext["pageContexts"] = [];
  for (const pageContext of prerenderContext.pageContexts) {
    for (const locale of LOCALES) {
      const urlOriginal = locale === DEFAULT_LOCALE ? pageContext.urlOriginal : localizedPath(pageContext.urlOriginal, locale);
      pageContexts.push({ ...pageContext, urlOriginal, locale } as (typeof pageContexts)[number]);
    }
  }
  return { prerenderContext: { pageContexts } };
}
