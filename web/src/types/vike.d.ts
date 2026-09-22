import type { Locale } from "#src/lib/locale";
import type { SiteSettings } from "#src/lib/api";
import type { Theme } from "#src/lib/theme";

declare global {
  namespace Vike {
    interface PageContext {
      locale: Locale;
      settings?: SiteSettings;
      /** The visitor's explicit choice; absent means "follow the OS". */
      theme?: Theme;
    }
  }
}

export {};
