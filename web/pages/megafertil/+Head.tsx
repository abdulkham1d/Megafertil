// +Head renders outside +Layout (no I18nextProvider): translate via getI18n(locale).
import { useData } from "vike-react/useData";
import { usePageContext } from "vike-react/usePageContext";
import { JsonLd } from "#src/components/JsonLd";
import { PreloadImage } from "#src/components/PreloadImage";
import { getI18n } from "#src/i18n";
import type { Locale } from "#src/lib/locale";
import { breadcrumbLd, productLd } from "#src/lib/seo";
import type { Data } from "./+data";

export default function Head() {
  const { product, settings } = useData<Data>();
  const locale = usePageContext().locale as Locale;
  const t = getI18n(locale).t;
  return (
    <>
      <PreloadImage name="megafertil-180-front" crop="4x3" desktopCrop="1x1" sizes="(min-width: 768px) 55vw, 100vw" />
      <JsonLd data={productLd(product.name, t("product.description"), product.variants, settings.currency, locale)} />
      <JsonLd
        data={breadcrumbLd(
          [
            { name: t("brand.site"), path: "/" },
            { name: product.name, path: "/megafertil" },
          ],
          locale,
        )}
      />
    </>
  );
}
