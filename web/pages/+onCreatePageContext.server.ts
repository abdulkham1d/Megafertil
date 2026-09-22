// Site settings (contacts, currency) for every server-rendered page: footer, JSON-LD.
// Cached 30 s by serverFetch; a CRM outage leaves the defaults. Vike awaits async hooks.
// The theme cookie is read here too, so +htmlAttributes can put it on <html> before the
// first paint (src/lib/theme.ts).
import type { PageContextServer } from "vike/types";
import { loadSettings } from "#src/lib/content";
import type { Locale } from "#src/lib/locale";
import { parseThemeCookie } from "#src/lib/theme";

function cookieHeader(pageContext: PageContextServer): string | null {
  // Vike normalises the request headers into `headers`; `headersOriginal` is the Fetch
  // API object the server adapter passed in (web/+server.ts).
  const { headers, headersOriginal } = pageContext as {
    headers?: Record<string, string>;
    headersOriginal?: Headers;
  };
  return headers?.cookie ?? headersOriginal?.get("cookie") ?? null;
}

export default async function onCreatePageContext(pageContext: PageContextServer): Promise<void> {
  pageContext.settings = await loadSettings((pageContext.locale ?? "uz") as Locale);
  pageContext.theme = parseThemeCookie(cookieHeader(pageContext)) ?? undefined;
}
