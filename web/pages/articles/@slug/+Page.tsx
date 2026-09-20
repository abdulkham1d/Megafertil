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
      <nav aria-label="Breadcrumb" className="text-sm text-muted">
        <Link href="/articles" className="hover:text-brand-700">
          {t("articles.back")}
        </Link>
      </nav>
      <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-brand-600">{t(`articles.categories.${article.category}`)}</p>
      <h1 className="mt-2 text-3xl font-bold leading-tight tracking-tight md:text-4xl">{article.title}</h1>
      <p className="mt-3 text-sm text-muted">
        {t("articles.published")} {formatDate(article.published_at, locale)}
        {article.author ? ` · ${article.author}` : ""}
      </p>
      {article.lead && <p className="mt-6 text-lg text-ink-soft">{article.lead}</p>}
      {article.cover && (
        <img src={article.cover} alt="" width={1200} height={675} className="mt-6 aspect-video w-full rounded-[var(--radius-card)] object-cover" />
      )}
      <div className="prose-site mt-8 text-lg" dangerouslySetInnerHTML={{ __html: article.body_html }} data-testid="article-body" />
      <div className="mt-12 flex flex-col gap-3 sm:flex-row">
        <Link href="/test" className="btn-primary">{t("cta.test")}</Link>
        <Link href="/megafertil" className="btn-secondary">{t("cta.learnMore")}</Link>
      </div>
    </article>
  );
}
