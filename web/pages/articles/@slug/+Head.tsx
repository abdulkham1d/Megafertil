// +Head renders outside +Layout (no I18nextProvider): translate via getI18n(locale).
import { useData } from "vike-react/useData";
import { usePageContext } from "vike-react/usePageContext";
import { JsonLd } from "#src/components/JsonLd";
import { getI18n } from "#src/i18n";
import type { Locale } from "#src/lib/locale";
import { articleLd, breadcrumbLd } from "#src/lib/seo";
import type { Data } from "./+data";

export default function Head() {
  const { article } = useData<Data>();
  const locale = usePageContext().locale as Locale;
  const t = getI18n(locale).t;
  return (
    <>
      <meta property="article:published_time" content={article.published_at} />
      <JsonLd data={articleLd(article, locale, t("brand.maker"))} />
      <JsonLd
        data={breadcrumbLd(
          [
            { name: t("brand.site"), path: "/" },
            { name: t("articles.heading"), path: "/articles" },
            { name: article.title, path: `/articles/${article.slug}` },
          ],
          locale,
        )}
      />
    </>
  );
}
