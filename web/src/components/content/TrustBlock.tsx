// Trust (TZ §8): only what the client supplied — the maker, certificates and video when
// uploaded, verified reviews when they exist. No placeholder testimonials, ever.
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
  // Only facts that are true today: the certificate card appears once documents are uploaded.
  const facts = [
    { icon: Factory, text: t("trust.maker", { maker: t("brand.maker") }) },
    ...(certificates.length ? [{ icon: Certificate, text: t("trust.certificates", { count: certificates.length }) }] : []),
    { icon: SealCheck, text: reviews.length ? t("trust.reviews", { count: reviews.length }) : t("trust.reviewsPending") },
  ];
  return (
    <div className={"grid gap-4 " + (compact ? "sm:grid-cols-3" : "md:grid-cols-3")} data-testid="trust">
      {facts.map(({ icon: Icon, text }) => (
        <div key={text} className="card flex items-start gap-4 p-5">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand-100 text-brand-700">
            <Icon size={22} weight="duotone" aria-hidden="true" />
          </div>
          <p className="text-ink-soft">{text}</p>
        </div>
      ))}
    </div>
  );
}
