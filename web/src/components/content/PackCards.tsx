// The packs (variants): the 180-capsule pack is the featured offer (tinted, larger),
// the rest sit beside it. Prices come from the API; without a public price the card
// says "price on request" and still leads to the order form with the pack preselected.
import { useTranslation } from "react-i18next";
import { Link } from "#src/components/Link";
import { formatAmount } from "#src/features/order/order";
import type { ProductVariant, SiteSettings } from "#src/lib/api";

interface PackCardsProps {
  variants: ProductVariant[];
  settings: SiteSettings;
}

function Price({ variant, currency }: { variant: ProductVariant; currency: string }) {
  const { t } = useTranslation();
  if (variant.price === null) return <span className="text-lg font-semibold text-ink-soft">{t("product.packs.priceOnRequest")}</span>;
  return (
    <span className="text-2xl font-extrabold tracking-tight">
      {formatAmount(variant.price)} <span className="text-base font-semibold text-ink-soft">{currency}</span>
      {variant.old_price !== null && variant.old_price > variant.price && (
        <span className="ml-2 text-base font-medium text-muted line-through">{formatAmount(variant.old_price)}</span>
      )}
    </span>
  );
}

export function PackCards({ variants, settings }: PackCardsProps) {
  const { t } = useTranslation();
  if (variants.length === 0) return null;
  const [featured, ...rest] = variants;
  if (!featured) return null;
  return (
    <div className="grid gap-4 md:grid-cols-5" data-testid="packs">
      <div className="card flex flex-col border-brand-200 bg-brand-50/70 p-6 md:col-span-3 md:p-8">
        <p className="text-sm font-semibold text-brand-700">{t("product.packs.featured")}</p>
        <h3 className="mt-2 text-3xl font-extrabold tracking-tight">{featured.title}</h3>
        {!featured.title.includes(String(featured.capsules)) && (
          <p className="mt-1 text-ink-soft">{t("product.packs.capsules", { count: featured.capsules })}</p>
        )}
        <p className="mt-6">
          <Price variant={featured} currency={settings.currency} />
        </p>
        <Link href={`/order?variant=${featured.id}`} className="btn-primary mt-6 self-start">
          {t("cta.order")}
        </Link>
      </div>
      <div className="grid gap-4 md:col-span-2">
        {rest.map((v) => (
          <div key={v.id} className="card flex flex-col p-6">
            <p className="text-sm font-semibold text-muted">{t("product.pack")}</p>
            <h3 className="mt-1 text-2xl font-bold tracking-tight">{v.title}</h3>
            {!v.title.includes(String(v.capsules)) && (
              <p className="mt-1 text-ink-soft">{t("product.packs.capsules", { count: v.capsules })}</p>
            )}
            <p className="mt-4">
              <Price variant={v} currency={settings.currency} />
            </p>
            <Link href={`/order?variant=${v.id}`} className="btn-secondary mt-5 self-start">
              {t("cta.order")}
            </Link>
          </div>
        ))}
      </div>
    </div>
  );
}
