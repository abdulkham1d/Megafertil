// The packs (variants): the 180-capsule pack is the featured offer (larger, ink border),
// the rest sit beside it. Prices come from the API; without a public price the card
// says "price on request" and still leads to the order form with the pack preselected.
import { m } from "motion/react";
import { useTranslation } from "react-i18next";
import { Link } from "#src/components/Link";
import { spring } from "#src/motion/tokens";
import { formatAmount } from "#src/features/order/order";
import type { ProductVariant, SiteSettings } from "#src/lib/api";

interface PackCardsProps {
  variants: ProductVariant[];
  settings: SiteSettings;
}

function Price({ variant, currency }: { variant: ProductVariant; currency: string }) {
  const { t } = useTranslation();
  if (variant.price === null) return <span className="text-base text-ink-soft">{t("product.packs.priceOnRequest")}</span>;
  return (
    <span className="font-display text-[1.75rem] font-medium leading-none text-ink">
      {formatAmount(variant.price)} <span className="font-sans text-base font-medium text-ink-soft">{currency}</span>
      {variant.old_price !== null && variant.old_price > variant.price && <span className="ml-2 font-sans text-base text-muted line-through">{formatAmount(variant.old_price)}</span>}
    </span>
  );
}

export function PackCards({ variants, settings }: PackCardsProps) {
  const { t } = useTranslation();
  if (variants.length === 0) return null;
  const [featured, ...rest] = variants;
  if (!featured) return null;
  return (
    <div className="grid gap-4 md:grid-cols-12 md:gap-5" data-testid="packs">
      <m.div className="card flex flex-col border-ink p-6 md:col-span-7 md:p-9" whileHover={{ y: -4 }} transition={spring}>
        <p className="text-sm font-semibold text-muted">{t("product.packs.featured")}</p>
        <h3 className="mt-3 font-display text-[2.125rem] font-medium leading-none md:text-[2.75rem]">{featured.title}</h3>
        {!featured.title.includes(String(featured.capsules)) && <p className="mt-2 text-ink-soft">{t("product.packs.capsules", { count: featured.capsules })}</p>}
        <p className="mt-7">
          <Price variant={featured} currency={settings.currency} />
        </p>
        <Link href={`/order?variant=${featured.id}`} className="btn-primary mt-7 self-start">
          {t("cta.order")}
        </Link>
      </m.div>
      <div className="grid gap-4 md:col-span-5">
        {rest.map((v) => (
          <m.div key={v.id} className="card flex flex-col p-6" whileHover={{ y: -4 }} transition={spring}>
            <p className="text-sm font-semibold text-muted">{t("product.pack")}</p>
            <h3 className="mt-2 font-display text-[1.75rem] font-medium leading-none">{v.title}</h3>
            {!v.title.includes(String(v.capsules)) && <p className="mt-2 text-ink-soft">{t("product.packs.capsules", { count: v.capsules })}</p>}
            <p className="mt-5">
              <Price variant={v} currency={settings.currency} />
            </p>
            <Link href={`/order?variant=${v.id}`} className="btn-secondary mt-5 self-start">
              {t("cta.order")}
            </Link>
          </m.div>
        ))}
      </div>
    </div>
  );
}
