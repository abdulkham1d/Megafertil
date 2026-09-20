// Regions of Uzbekistan for the order form (TZ §14), labels per language.
import type { Locale } from "./locale";

export interface Region {
  code: string;
  uz: string;
  ru: string;
}

export const REGIONS: readonly Region[] = [
  { code: "tashkent_city", uz: "Toshkent shahri", ru: "Ташкент" },
  { code: "tashkent", uz: "Toshkent viloyati", ru: "Ташкентская область" },
  { code: "andijan", uz: "Andijon", ru: "Андижанская область" },
  { code: "bukhara", uz: "Buxoro", ru: "Бухарская область" },
  { code: "fergana", uz: "Farg‘ona", ru: "Ферганская область" },
  { code: "jizzakh", uz: "Jizzax", ru: "Джизакская область" },
  { code: "namangan", uz: "Namangan", ru: "Наманганская область" },
  { code: "navoi", uz: "Navoiy", ru: "Навоийская область" },
  { code: "kashkadarya", uz: "Qashqadaryo", ru: "Кашкадарьинская область" },
  { code: "samarkand", uz: "Samarqand", ru: "Самаркандская область" },
  { code: "surkhandarya", uz: "Surxondaryo", ru: "Сурхандарьинская область" },
  { code: "syrdarya", uz: "Sirdaryo", ru: "Сырдарьинская область" },
  { code: "khorezm", uz: "Xorazm", ru: "Хорезмская область" },
  { code: "karakalpakstan", uz: "Qoraqalpog‘iston", ru: "Каракалпакстан" },
];

export function regionLabel(code: string, locale: Locale): string {
  const region = REGIONS.find((r) => r.code === code);
  return region ? region[locale] : code;
}
