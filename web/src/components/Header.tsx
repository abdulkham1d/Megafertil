import { useState } from "react";
import { useTranslation } from "react-i18next";
import { usePageContext } from "vike-react/usePageContext";
import { List, X } from "@phosphor-icons/react";
import { LOCALES, LOCALE_NAMES, localizedPath, type Locale } from "#src/lib/locale";
import { Link } from "./Link";

const NAV: { key: "product" | "test" | "consultation" | "articles" | "faq"; href: string }[] = [
  { key: "product", href: "/megafertil" },
  { key: "test", href: "/test" },
  { key: "consultation", href: "/consultation" },
  { key: "articles", href: "/articles" },
  { key: "faq", href: "/faq" },
];

export function Header() {
  const { t } = useTranslation();
  const pageContext = usePageContext();
  const locale = pageContext.locale as Locale;
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-surface/90 backdrop-blur">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2">
        {t("nav.skipToContent")}
      </a>
      <div className="container-page flex h-16 items-center justify-between gap-4">
        <Link href="/" className="flex items-baseline gap-1 text-lg font-extrabold tracking-tight text-brand-800">
          {t("brand.site")}
          <span className="text-xs font-semibold uppercase tracking-wide text-amber-500">Premium</span>
        </Link>

        <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
          {NAV.map((item) => (
            <Link
              key={item.key}
              href={item.href}
              className="rounded-md px-3 py-2 text-sm font-medium text-ink-soft hover:bg-brand-50 hover:text-brand-700 aria-[current=page]:text-brand-700"
            >
              {t(`nav.${item.key}`)}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          <LanguageSwitch locale={locale} pathname={pageContext.urlPathname} />
          <Link href="/order" className="btn-primary hidden !py-2.5 !min-h-11 md:inline-flex">
            {t("cta.order")}
          </Link>
          <button
            type="button"
            className="btn-ghost !px-2.5 md:hidden"
            aria-expanded={open}
            aria-controls="mobile-nav"
            aria-label={open ? t("nav.close") : t("nav.menu")}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? <X size={24} weight="bold" /> : <List size={24} weight="bold" />}
          </button>
        </div>
      </div>

      {open && (
        <nav id="mobile-nav" aria-label="Main" className="border-t border-line bg-surface md:hidden">
          <div className="container-page flex flex-col py-2">
            {NAV.map((item) => (
              <Link
                key={item.key}
                href={item.href}
                className="rounded-md px-3 py-3 text-base font-medium text-ink-soft hover:bg-brand-50"
                onClick={() => setOpen(false)}
              >
                {t(`nav.${item.key}`)}
              </Link>
            ))}
            <Link href="/order" className="btn-primary mt-2" onClick={() => setOpen(false)}>
              {t("cta.order")}
            </Link>
          </div>
        </nav>
      )}
    </header>
  );
}

function LanguageSwitch({ locale, pathname }: { locale: Locale; pathname: string }) {
  const { t } = useTranslation();
  return (
    <div className="flex items-center rounded-full border border-line p-0.5" role="group" aria-label={t("nav.language")}>
      {LOCALES.map((code) => (
        <a
          key={code}
          href={localizedPath(pathname, code)}
          hrefLang={code}
          lang={code}
          aria-current={code === locale ? "true" : undefined}
          className={
            "rounded-full px-2.5 py-1 text-xs font-semibold uppercase " +
            (code === locale ? "bg-brand-600 text-white" : "text-ink-soft hover:text-brand-700")
          }
          title={LOCALE_NAMES[code]}
        >
          {code}
        </a>
      ))}
    </div>
  );
}
