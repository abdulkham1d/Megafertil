import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { usePageContext } from "vike-react/usePageContext";
import { OrderForm } from "#src/features/order/OrderForm";
import type { Locale } from "#src/lib/locale";
import type { Data } from "./+data";

export default function Page() {
  const { t } = useTranslation();
  const { variants, settings, initialVariantId } = useData<Data>();
  const locale = usePageContext().locale as Locale;
  return (
    <div className="container-page py-8 md:py-12">
      <h1 className="display-2">{t("order.title")}</h1>
      <p className="mt-4 max-w-[56ch] text-lg text-ink-soft">{t("order.description")}</p>
      <div className="mt-8">
        {variants.length ? (
          <OrderForm variants={variants} settings={settings} locale={locale} initialVariantId={initialVariantId} />
        ) : (
          <p className="text-muted">{t("order.unavailable")}</p>
        )}
      </div>
    </div>
  );
}
