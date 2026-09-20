// Trust (TZ §8): only what the client supplied. A typographic band, not a card grid:
// the maker, the certificate count once documents are uploaded, the reviews policy.
// No placeholder testimonials, no invented numbers, ever.
import { useTranslation } from "react-i18next";
import { Certificate, Factory, SealCheck } from "@phosphor-icons/react";
import type { ProductMedia, Review } from "#src/lib/api";

interface TrustBlockProps {
  media: ProductMedia[];
  reviews: Review[];
  compact?: boolean;
}

export function TrustBlock({ media, reviews, compact = false }: TrustBlockProps) {
  const { t } = useTranslation();
  const certificates = media.filter((m) => m.kind === "certificate");
  // Only facts that are true today: the certificate line appears once documents exist.
  const facts = [
    { icon: Factory, text: t("trust.maker", { maker: t("brand.maker") }) },
    ...(certificates.length ? [{ icon: Certificate, text: t("trust.certificates", { count: certificates.length }) }] : []),
    { icon: SealCheck, text: reviews.length ? t("trust.reviews", { count: reviews.length }) : t("trust.reviewsPending") },
  ];
  return (
    <ul className={"band grid gap-5 " + (compact ? "" : "md:grid-cols-2")} data-testid="trust">
      {facts.map(({ icon: Icon, text }) => (
        <li key={text} className="flex items-start gap-4">
          <Icon size={26} weight="duotone" aria-hidden="true" className="mt-0.5 shrink-0 text-brand-600" />
          <p className="text-base font-medium text-ink md:text-lg">{text}</p>
        </li>
      ))}
    </ul>
  );
}
