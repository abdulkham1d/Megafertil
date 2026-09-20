import { usePageContext } from "vike-react/usePageContext";
import { LOCALES, localizedPath, type Locale } from "#src/lib/locale";

const SITE_URL = (import.meta.env.PUBLIC_SITE_URL as string | undefined) ?? "https://megafertil.uz";

// Per-page <head>: canonical + hreflang pairs for every page, brand OG defaults.
// Page-specific title/description come from each page's +title / +description.
export default function Head() {
  const pageContext = usePageContext();
  const locale = (pageContext.locale as Locale | undefined) ?? "uz";
  const path = pageContext.urlPathname;
  const canonical = `${SITE_URL}${localizedPath(path, locale)}`;
  return (
    <>
      <link rel="canonical" href={canonical} />
      {LOCALES.map((code) => (
        <link key={code} rel="alternate" hrefLang={code} href={`${SITE_URL}${localizedPath(path, code)}`} />
      ))}
      <link rel="alternate" hrefLang="x-default" href={`${SITE_URL}${localizedPath(path, "uz")}`} />
      <meta property="og:type" content="website" />
      <meta property="og:site_name" content="MegaFertil" />
      <meta property="og:url" content={canonical} />
      <meta property="og:locale" content={locale === "ru" ? "ru_RU" : "uz_UZ"} />
      <meta property="og:image" content={`${SITE_URL}/img/product/megafertil-180-front.webp`} />
      <meta name="twitter:card" content="summary_large_image" />
      <meta name="theme-color" content="#3f2f9f" />
      <link rel="icon" href="/favicon.svg" type="image/svg+xml" />
    </>
  );
}
