import { usePageContext } from "vike-react/usePageContext";
// The global stylesheets are imported as URLs from the Head rather than as modules from
// +Layout: as module imports Vike emitted every rule twice (a static asset plus the page
// chunk's CSS) and each page paid a 7.5 kB gz render-blocking copy. Vike still registers
// the URL assets and injects its own <link>s; the explicit links below keep the imports
// alive in the client bundle (the browser fetches each URL once).
import fontsCss from "#src/fonts.css?url";
import stylesCss from "#src/styles.css?url";
import { JsonLd } from "#src/components/JsonLd";
import { getI18n } from "#src/i18n";
import { LOCALES, localizedPath, type Locale } from "#src/lib/locale";
import { SITE_URL, ogLocales, organizationLd } from "#src/lib/seo";
import { THEME_COLORS } from "#src/lib/theme";

// Per-page <head>: canonical + hreflang pairs for every page, brand OG defaults.
// Page-specific title/description come from each page's +title / +description.
export default function Head() {
  const pageContext = usePageContext();
  const locale = (pageContext.locale as Locale | undefined) ?? "uz";
  const path = pageContext.urlPathname;
  const canonical = `${SITE_URL}${localizedPath(path, locale)}`;
  const settings = pageContext.settings as { phone?: string } | undefined;
  // One og:type / og:image per page: articles use their cover, the product page its type.
  const article = (pageContext.data as { article?: { cover?: string } } | undefined)?.article;
  const ogType = article ? "article" : path === "/megafertil" ? "product" : "website";
  const ogImage = article?.cover ? `${SITE_URL}${article.cover}` : `${SITE_URL}/img/og.jpg`;
  const og = ogLocales(locale);
  return (
    <>
      <link rel="stylesheet" href={fontsCss} />
      <link rel="stylesheet" href={stylesCss} />
      <link rel="canonical" href={canonical} />
      {LOCALES.map((code) => (
        <link key={code} rel="alternate" hrefLang={code} href={`${SITE_URL}${localizedPath(path, code)}`} />
      ))}
      <link rel="alternate" hrefLang="x-default" href={`${SITE_URL}${localizedPath(path, "uz")}`} />
      <meta property="og:type" content={ogType} />
      <meta property="og:site_name" content="MegaFertil" />
      <meta property="og:url" content={canonical} />
      <meta property="og:locale" content={og.locale} />
      {og.alternates.map((code) => (
        <meta key={code} property="og:locale:alternate" content={code} />
      ))}
      <meta property="og:image" content={ogImage} />
      {!article?.cover && <meta property="og:image:width" content="1200" />}
      {!article?.cover && <meta property="og:image:height" content="630" />}
      <meta name="twitter:card" content="summary_large_image" />
      <JsonLd data={organizationLd(getI18n(locale).t("brand.maker"), settings?.phone ?? "")} />
      {/* browser chrome follows the page: the chosen theme, or the OS when none was chosen */}
      {pageContext.theme ? (
        <meta name="theme-color" content={THEME_COLORS[pageContext.theme]} />
      ) : (
        <>
          <meta name="theme-color" media="(prefers-color-scheme: light)" content={THEME_COLORS.light} />
          <meta name="theme-color" media="(prefers-color-scheme: dark)" content={THEME_COLORS.dark} />
        </>
      )}
      {/* the .ico (16/32/48) for browsers without SVG icons; sizes keeps Chrome on the SVG */}
      <link rel="icon" href="/favicon.ico" sizes="32x32" />
      <link rel="icon" href="/favicon.svg" type="image/svg+xml" />
      <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
    </>
  );
}
