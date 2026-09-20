import type { PageContext } from "vike/types";
import { modifyUrl } from "vike/modifyUrl";
import { extractLocale } from "#src/lib/locale";

// "/ru/test" -> locale ru, route "/test"; "/test" -> uz (default, no prefix).
export function onBeforeRoute(pageContext: PageContext) {
  const { locale, pathname } = extractLocale(pageContext.urlParsed.pathname);
  return {
    pageContext: {
      locale,
      urlLogical: modifyUrl(pageContext.urlParsed.href, { pathname }),
    },
  };
}
