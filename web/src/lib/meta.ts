import type { PageContext } from "vike/types";
import { getI18n } from "#src/i18n";
import type { Locale } from "./locale";

/** +title / +description helpers: translate a key for the request's locale. */
export const titleFor = (key: string) => (pageContext: PageContext) =>
  getI18n((pageContext.locale as Locale | undefined) ?? "uz").t(key);
export const descriptionFor = titleFor;
