// "For whom" (TZ §2): the 45-capsule pack photo beside three labelled rows for men,
// women and couples. A labelled list, not three cards and not icons (design audit 2).
import { useTranslation } from "react-i18next";
import { Reveal, RevealItem } from "#src/components/Reveal";
import { ProductPhoto } from "#src/components/content/ProductPhoto";

const ROWS = ["men", "women", "couples"] as const;

export function AudienceBlock() {
  const { t } = useTranslation();
  return (
    <div className="grid gap-10 md:grid-cols-12 md:items-center md:gap-12" data-testid="audience">
      <figure className="md:col-span-5">
        <ProductPhoto
          name="megafertil-45-lifestyle"
          alt={t("product.photos.lifestyle45")}
          sizes="(min-width: 768px) 40vw, 100vw"
          className="photo h-auto w-full"
          style={{ aspectRatio: "4 / 5", objectPosition: "center 60%" }}
        />
      </figure>
      <Reveal as="dl" stagger className="md:col-span-6 md:col-start-7">
        {ROWS.map((key) => (
          <RevealItem key={key} as="div" className="rule grid grid-cols-[6.5rem_1fr] gap-4 py-6 first:border-t-0 first:pt-0 last:pb-0 sm:grid-cols-[8rem_1fr] sm:gap-6">
            <dt className="pt-0.5 text-sm font-semibold text-muted">{t(`home.audience.${key}.title`)}</dt>
            <dd className="text-lg text-ink">{t(`home.audience.${key}.text`)}</dd>
          </RevealItem>
        ))}
      </Reveal>
    </div>
  );
}
