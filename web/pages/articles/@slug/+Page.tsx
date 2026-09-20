// One article: sanitised HTML from the admin (website/html.py allow-list, CSP on top).
import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { usePageContext } from "vike-react/usePageContext";
import { Link } from "#src/components/Link";
import { formatDate } from "#src/lib/format";
import type { Locale } from "#src/lib/locale";
import type { Data } from "./+data";

export default function Page() {
  const { t } = useTranslation();
  const { article } = useData<Data>();
  const locale = usePageContext().locale as Locale;
  return (
    <article className="container-page max-w-3xl py-10 md:py-16">
      <nav aria-label="Breadcrumb" className="text-sm">
        <Link href="/articles" className="link !font-medium">
          {t("articles.back")}
        </Link>
      </nav>
      <h1 className="display-1 mt-6 !text-[2.5rem] md:!text-[3.25rem]">{article.title}</h1>
      <p className="mt-5 text-sm text-muted">
        {t(`articles.categories.${article.category}`)} · {t("articles.published")} {formatDate(article.published_at, locale)}
        {article.author ? ` · ${article.author}` : ""}
      </p>
      {article.lead && <p className="lead mt-6">{article.lead}</p>}
      {article.cover && (
        <img src={article.cover} alt="" width={1200} height={675} className="photo mt-8 aspect-video w-full" />
      )}
      <div className="prose-site mt-8 text-lg" dangerouslySetInnerHTML={{ __html: article.body_html }} data-testid="article-body" />
      <div className="mt-14 flex flex-col gap-4 border-t border-line pt-8 sm:flex-row sm:items-center sm:gap-6">
        <Link href="/test" className="btn-primary">{t("cta.test")}</Link>
        <Link href="/megafertil" className="link">{t("cta.learnMore")}</Link>
      </div>
    </article>
  );
}
