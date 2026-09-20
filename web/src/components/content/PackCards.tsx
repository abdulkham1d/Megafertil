// The packs (variants) with their public price or "price on request"; each card leads
// to the order form with that pack preselected.
import { useTranslation } from "react-i18next";
import { Link } from "#src/components/Link";
import { formatAmount } from "#src/features/order/order";
import type { ProductVariant, SiteSettings } from "#src/lib/api";

interface PackCardsProps {
  variants: ProductVariant[];
  settings: SiteSettings;
}

export function PackCards({ variants, settings }: PackCardsProps) {
  const { t } = useTranslation();
  if (variants.length === 0) return null;
  return (
    <div className="grid gap-4 sm:grid-cols-2" data-testid="packs">
      {variants.map((v, i) => (
        <div key={v.id} className={"card flex flex-col p-6 " + (i === 0 ? "border-brand-300" : "")}>
          <p className="text-sm font-semibold text-muted">{t("product.pack")}</p>
          <h3 className="mt-1 text-2xl font-bold">{v.title}</h3>
          {!v.title.includes(String(v.capsules)) && (
            <p className="mt-1 text-ink-soft">{t("product.packs.capsules", { count: v.capsules })}</p>
          )}
          <p className="mt-4 text-xl font-bold">
            {v.price === null ? (
              <span className="text-ink-soft">{t("product.packs.priceOnRequest")}</span>
            ) : (
              <>
                {formatAmount(v.price)} {settings.currency}
                {v.old_price !== null && v.old_price > v.price && (
                  <span className="ml-2 text-base font-medium text-muted line-through">{formatAmount(v.old_price)}</span>
                )}
              </>
            )}
          </p>
          <Link href={`/order?variant=${v.id}`} className={"mt-6 " + (i === 0 ? "btn-primary" : "btn-secondary")}>
            {t("cta.order")}
          </Link>
        </div>
      ))}
    </div>
  );
}
