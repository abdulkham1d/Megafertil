// URL scheme: Uzbek (default) lives at "/…", Russian at "/ru/…". The locale is
// extracted once in pages/+onBeforeRoute.ts and travels in pageContext.locale.

export type Locale = "uz" | "ru";

export const LOCALES: readonly Locale[] = ["uz", "ru"] as const;
export const DEFAULT_LOCALE: Locale = "uz";

export function isLocale(value: string): value is Locale {
  return (LOCALES as readonly string[]).includes(value);
}

/** "/ru/test?x=1" -> { locale: "ru", pathname: "/test" }; "/test" -> uz. */
export function extractLocale(pathname: string): { locale: Locale; pathname: string } {
  const [, first = "", ...rest] = pathname.split("/");
  if (isLocale(first) && first !== DEFAULT_LOCALE) {
    const stripped = "/" + rest.join("/");
    return { locale: first, pathname: stripped === "/" ? "/" : stripped.replace(/\/+$/, "") || "/" };
  }
  return { locale: DEFAULT_LOCALE, pathname: pathname || "/" };
}

/** Path for a locale: localizedPath("/test", "ru") -> "/ru/test"; uz stays bare. */
export function localizedPath(pathname: string, locale: Locale): string {
  const clean = pathname.startsWith("/") ? pathname : `/${pathname}`;
  if (locale === DEFAULT_LOCALE) return clean;
  return clean === "/" ? `/${locale}` : `/${locale}${clean}`;
}

export const HTML_LANG: Record<Locale, string> = { uz: "uz", ru: "ru" };
export const LOCALE_NAMES: Record<Locale, string> = { uz: "O‘zbekcha", ru: "Русский" };
