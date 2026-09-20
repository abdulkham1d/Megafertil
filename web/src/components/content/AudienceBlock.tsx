// "For whom" (TZ §2): one composed block, the product photo beside three rows for
// men, women and couples. Not three equal cards (skill §9.C).
import { useTranslation } from "react-i18next";
import { GenderFemale, GenderMale, UsersThree } from "@phosphor-icons/react";
import { ProductPhoto } from "#src/components/content/ProductPhoto";

const ROWS = [
  { key: "men", icon: GenderMale },
  { key: "women", icon: GenderFemale },
  { key: "couples", icon: UsersThree },
] as const;

export function AudienceBlock() {
  const { t } = useTranslation();
  return (
    <div className="grid items-center gap-8 md:grid-cols-12 md:gap-12" data-testid="audience">
      <figure className="md:col-span-5">
        <ProductPhoto
          name="megafertil-180-lifestyle"
          alt={t("product.photos.lifestyle180")}
          sizes="(min-width: 768px) 40vw, 100vw"
          className="h-auto w-full rounded-[var(--radius-card)] object-cover"
          style={{ aspectRatio: "1 / 1", objectPosition: "center 45%" }}
        />
      </figure>
      <ul className="md:col-span-7">
        {ROWS.map(({ key, icon: Icon }) => (
          <li key={key} className="flex gap-5 border-t border-line py-6 first:border-t-0 first:pt-0 last:pb-0">
            <Icon size={28} weight="duotone" aria-hidden="true" className="mt-1 shrink-0 text-brand-600" />
            <div>
              <h3 className="text-xl font-bold">{t(`home.audience.${key}.title`)}</h3>
              <p className="mt-1 text-lg text-ink-soft">{t(`home.audience.${key}.text`)}</p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
