// Site settings (contacts, currency) for every server-rendered page: footer, JSON-LD.
// Cached 30 s by serverFetch; a CRM outage leaves the defaults. Vike awaits async hooks.
import type { PageContextServer } from "vike/types";
import { loadSettings } from "#src/lib/content";
import type { Locale } from "#src/lib/locale";

export default async function onCreatePageContext(pageContext: PageContextServer): Promise<void> {
  pageContext.settings = await loadSettings((pageContext.locale ?? "uz") as Locale);
}
