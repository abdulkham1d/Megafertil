import type { Locale } from "#src/lib/locale";
import type { SiteSettings } from "#src/lib/api";

declare global {
  namespace Vike {
    interface PageContext {
      locale: Locale;
      settings?: SiteSettings;
    }
  }
}

export {};
