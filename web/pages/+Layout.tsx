import type { ReactNode } from "react";
import { I18nextProvider } from "react-i18next";
import { usePageContext } from "vike-react/usePageContext";
import { getI18n } from "#src/i18n";
import type { Locale } from "#src/lib/locale";
import { Header } from "#src/components/Header";
import { Footer } from "#src/components/Footer";
import { StickyCta } from "#src/components/StickyCta";
import { PageTracking } from "#src/components/PageTracking";
import { MotionProvider } from "#src/motion/MotionProvider";
import { PageEnter } from "#src/motion/PageEnter";

export default function Layout({ children }: { children: ReactNode }) {
  const pageContext = usePageContext();
  const locale = (pageContext.locale as Locale | undefined) ?? "uz";
  const i18n = getI18n(locale);
  const settings = pageContext.settings as { phone?: string; telegram?: string } | undefined;
  // The sticky order/test bar makes no sense inside the test or the order form itself.
  const path = pageContext.urlPathname;
  const showSticky = !["/test", "/order", "/consultation"].includes(path);
  return (
    <I18nextProvider i18n={i18n}>
      <MotionProvider>
        <div className={"flex min-h-dvh flex-col " + (showSticky ? "pb-20 md:pb-0" : "")}>
          <PageTracking locale={locale} pathname={path} />
          <Header />
          <main id="main" className="flex-1">
            <PageEnter pathname={path}>{children}</PageEnter>
          </main>
          <Footer {...(settings?.phone ? { phone: settings.phone } : {})} {...(settings?.telegram ? { telegram: settings.telegram } : {})} />
          {showSticky && <StickyCta />}
        </div>
      </MotionProvider>
    </I18nextProvider>
  );
}
