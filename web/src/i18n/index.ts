// One i18next instance per locale, created lazily and cached. The Layout hands the
// instance to <I18nextProvider>; no global instance is mutated, so concurrent SSR
// requests in different languages never leak into each other.
import i18next, { type i18n } from "i18next";
import type { Locale } from "#src/lib/locale";
import uz from "./uz.json";
import ru from "./ru.json";

const resources = { uz: { translation: uz }, ru: { translation: ru } } as const;
const instances = new Map<Locale, i18n>();

export function getI18n(locale: Locale): i18n {
  const cached = instances.get(locale);
  if (cached) return cached;
  const instance = i18next.createInstance();
  void instance.init({
    resources,
    lng: locale,
    fallbackLng: "uz",
    interpolation: { escapeValue: false },
    initAsync: false,
    returnNull: false,
    returnObjects: true,
  });
  instances.set(locale, instance);
  return instance;
}
