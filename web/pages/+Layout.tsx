import "@fontsource-variable/manrope";
import "#src/styles.css";
import type { ReactNode } from "react";
import { I18nextProvider } from "react-i18next";
import { usePageContext } from "vike-react/usePageContext";
import { getI18n } from "#src/i18n";
import type { Locale } from "#src/lib/locale";
import { Header } from "#src/components/Header";
import { Footer } from "#src/components/Footer";
import { StickyCta } from "#src/components/StickyCta";

export default function Layout({ children }: { children: ReactNode }) {
  const pageContext = usePageContext();
  const locale = (pageContext.locale as Locale | undefined) ?? "uz";
  const i18n = getI18n(locale);
  const settings = pageContext.settings as { phone?: string; telegram?: string } | undefined;
  return (
    <I18nextProvider i18n={i18n}>
      <div className="flex min-h-dvh flex-col pb-20 md:pb-0">
        <Header />
        <main id="main" className="flex-1">
          {children}
        </main>
        <Footer {...(settings?.phone ? { phone: settings.phone } : {})} {...(settings?.telegram ? { telegram: settings.telegram } : {})} />
        <StickyCta />
      </div>
    </I18nextProvider>
  );
}
