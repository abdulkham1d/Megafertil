// Renders a component with the i18n provider and a mocked Vike page context.
import { render } from "@testing-library/react";
import type { ReactElement, ReactNode } from "react";
import { I18nextProvider } from "react-i18next";
import { vi } from "vitest";
import { getI18n } from "#src/i18n";
import { MotionProvider } from "#src/motion/MotionProvider";
import type { Locale } from "#src/lib/locale";

export const pageContextMock = { locale: "uz" as Locale, urlPathname: "/", is404: false };

vi.mock("vike-react/usePageContext", () => ({ usePageContext: () => pageContextMock }));

export function renderWithLocale(ui: ReactElement, locale: Locale = "uz", pathname = "/") {
  pageContextMock.locale = locale;
  pageContextMock.urlPathname = pathname;
  // A wrapper (not an inline provider) so that rerender() keeps the i18n instance.
  const i18n = getI18n(locale);
  const Wrapper = ({ children }: { children: ReactNode }) => (
    <I18nextProvider i18n={i18n}>
      <MotionProvider>{children}</MotionProvider>
    </I18nextProvider>
  );
  return render(ui, { wrapper: Wrapper });
}
