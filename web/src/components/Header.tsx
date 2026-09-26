import { AnimatePresence, m } from "motion/react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { usePageContext } from "vike-react/usePageContext";
import { List, X } from "@phosphor-icons/react";
import { LOCALES, LOCALE_NAMES, localizedPath, type Locale } from "#src/lib/locale";
import { ThemeToggle } from "./ThemeToggle";
import { EASE_IN, EASE_OUT, STAGGER } from "#src/motion/tokens";
import { Link } from "./Link";

const NAV: {
  key: "product" | "test" | "consultation" | "articles" | "faq";
  href: string;
}[] = [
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
    <header className="sticky top-0 z-30 border-b border-line bg-paper/95 backdrop-blur">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:z-50 focus:rounded-[var(--radius-control)] focus:bg-surface focus:px-3 focus:py-2">
        {t("nav.skipToContent")}
      </a>
      <div className="container-page flex h-16 items-center justify-between gap-3 lg:gap-4">
        {/* the link is a 40px tap target; the baseline pair inside keeps its place */}
        <Link href="/" className="flex min-h-10 items-center font-display text-[1.375rem] font-medium leading-none text-ink">
          <span className="flex items-baseline gap-1.5">
            {t("brand.site")}
            <span className="font-sans text-[0.6875rem] font-bold uppercase tracking-[0.12em] text-gold">Premium</span>
          </span>
        </Link>

        <nav aria-label="Main" className="hidden items-center gap-1 lg:flex">
          {NAV.map((item) => (
            <Link
              key={item.key}
              href={item.href}
              className="rounded-[var(--radius-control)] px-2 py-2 text-sm xl:px-3 font-medium text-ink-soft transition-colors duration-150 hover:text-ink aria-[current=page]:text-ink aria-[current=page]:underline aria-[current=page]:decoration-gold-soft aria-[current=page]:decoration-2 aria-[current=page]:underline-offset-8"
            >
              {t(`nav.${item.key}`)}
            </Link>
          ))}
        </nav>

        {/* on a phone the 40px language link carries its own side space, so the gaps around
            them shrink by as much: the glyphs stay where they were and the row is no wider */}
        <div className="flex items-center gap-1 lg:gap-3">
          <LanguageSwitch locale={locale} pathname={pageContext.urlPathname} />
          <ThemeToggle />
          <Link href="/order" className="btn-primary hidden !min-h-11 !px-4 !py-2.5 lg:inline-flex">
            {t("cta.order")}
          </Link>
          <button
            type="button"
            className="btn-ghost ml-1 !px-2 lg:hidden"
            aria-expanded={open}
            aria-controls="mobile-nav"
            aria-label={open ? t("nav.close") : t("nav.menu")}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? <X size={24} weight="regular" /> : <List size={24} weight="regular" />}
          </button>
        </div>
      </div>

      <AnimatePresence initial={false}>
        {open && (
          <m.nav
            key="mobile-nav"
            id="mobile-nav"
            aria-label="Main"
            className="overflow-hidden border-t border-line bg-paper lg:hidden"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1, transition: { duration: 0.28, ease: EASE_OUT, staggerChildren: STAGGER } }}
            exit={{ height: 0, opacity: 0, transition: { duration: 0.18, ease: EASE_IN } }}
          >
            <div className="container-page flex flex-col py-2">
              {NAV.map((item, i) => (
                <m.div key={item.key} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0, transition: { delay: 0.05 + i * STAGGER, duration: 0.25, ease: EASE_OUT } }}>
                  <Link href={item.href} className="rule block px-1 py-3.5 text-lg font-medium text-ink first:border-t-0 aria-[current=page]:text-accent" onClick={() => setOpen(false)}>
                    {t(`nav.${item.key}`)}
                  </Link>
                </m.div>
              ))}
              <Link href="/order" className="btn-primary mt-3 mb-2" onClick={() => setOpen(false)}>
                {t("cta.order")}
              </Link>
            </div>
          </m.nav>
        )}
      </AnimatePresence>
    </header>
  );
}

// Phones get one link to the other language: with both codes as 40px targets the row was
// 39px wider than a 360px screen (measured on a build). From lg up both codes show,
// with the desktop nav: at md (768) that row was 174-256px wider than the screen.
function LanguageSwitch({ locale, pathname }: { locale: Locale; pathname: string }) {
  const { t } = useTranslation();
  const other = LOCALES.find((code) => code !== locale) ?? locale;
  return (
    <>
      <a
        href={localizedPath(pathname, other)}
        hrefLang={other}
        lang={other}
        aria-label={LOCALE_NAMES[other]}
        title={LOCALE_NAMES[other]}
        className="inline-flex min-h-10 min-w-10 items-center justify-center rounded-[var(--radius-control)] text-sm font-semibold uppercase text-muted transition-colors duration-150 hover:text-ink lg:hidden"
      >
        {other}
      </a>
      <LanguageGroup locale={locale} pathname={pathname} label={t("nav.language")} />
    </>
  );
}

function LanguageGroup({ locale, pathname, label }: { locale: Locale; pathname: string; label: string }) {
  return (
    <div className="hidden items-center gap-0.5 text-sm font-semibold lg:flex" role="group" aria-label={label}>
      {LOCALES.map((code, i) => (
        <span key={code} className="flex items-center">
          {i > 0 && (
            <span aria-hidden="true" className="text-muted lg:px-1">
              /
            </span>
          )}
          <a
            href={localizedPath(pathname, code)}
            hrefLang={code}
            lang={code}
            aria-current={code === locale ? "true" : undefined}
            className={
              "inline-flex min-h-10 min-w-10 items-center justify-center rounded-[var(--radius-control)] px-1.5 py-1 uppercase lg:min-w-0 transition-colors duration-150 " +
              (code === locale ? "text-ink underline decoration-gold-soft decoration-2 underline-offset-4" : "text-muted hover:text-ink")
            }
            title={LOCALE_NAMES[code]}
          >
            {code}
          </a>
        </span>
      ))}
    </div>
  );
}
