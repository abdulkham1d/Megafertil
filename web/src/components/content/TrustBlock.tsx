// Trust (TZ §8): only what the client supplied, as a rule-separated fact strip — the
// maker, the certificate count once documents are uploaded, the reviews policy.
// No icons, no placeholder testimonials, no invented numbers, ever.
import { useTranslation } from "react-i18next";
import type { ProductMedia, Review } from "#src/lib/api";

interface TrustBlockProps {
  media: ProductMedia[];
  reviews: Review[];
}

export function TrustBlock({ media, reviews }: TrustBlockProps) {
  const { t } = useTranslation();
  const certificates = media.filter((m) => m.kind === "certificate");
  // Only facts that are true today: the certificate line appears once documents exist.
  const facts = [
    { label: t("trust.makerLabel"), text: t("brand.maker") },
    ...(certificates.length
      ? [
          {
            label: t("trust.certificatesLabel"),
            text: t("trust.certificates", { count: certificates.length }),
          },
        ]
      : []),
    {
      label: t("trust.reviewsLabel"),
      text: reviews.length ? t("trust.reviews", { count: reviews.length }) : t("trust.reviewsPending"),
    },
  ];
  return (
    <dl className="rule grid gap-6 border-b border-line py-8 sm:grid-cols-2 md:grid-cols-3 md:gap-10 md:py-10" data-testid="trust">
      {facts.map(({ label, text }) => (
        <div key={label}>
          <dt className="text-sm font-semibold text-muted">{label}</dt>
          <dd className="mt-1 font-display text-[1.375rem] font-medium leading-tight text-ink md:text-[1.625rem]">{text}</dd>
        </div>
      ))}
    </dl>
  );
}
