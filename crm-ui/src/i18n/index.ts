// UI strings: one JSON per language, nothing hardcoded in components. Russian is the
// first (and for now only) catalogue; Uzbek is added as src/i18n/uz.json and
// registered here when the client delivers it (CLAUDE.md rule 11).
import i18next from "i18next";
import { initReactI18next } from "react-i18next";
import ru from "./ru.json";

export const resources = { ru: { translation: ru } } as const;

void i18next.use(initReactI18next).init({
  resources,
  lng: "ru",
  fallbackLng: "ru",
  interpolation: { escapeValue: false },
  returnNull: false,
});

export default i18next;
