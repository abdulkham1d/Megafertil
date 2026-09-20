import { useTranslation } from "react-i18next";
import { usePageContext } from "vike-react/usePageContext";
import { Link } from "#src/components/Link";
import type { ArticleSummary } from "#src/lib/api";
import { formatDate } from "#src/lib/format";
import type { Locale } from "#src/lib/locale";

interface ArticleCardProps {
  article: ArticleSummary;
}

export function ArticleCard({ article }: ArticleCardProps) {
  const { t } = useTranslation();
  const locale = usePageContext().locale as Locale;
  return (
    <article className="card flex h-full flex-col overflow-hidden">
      {article.cover ? (
        <img src={article.cover} alt="" loading="lazy" width={800} height={450} className="aspect-video w-full object-cover" />
      ) : (
        <div className="aspect-video w-full bg-brand-50" aria-hidden="true" />
      )}
      <div className="flex flex-1 flex-col p-5">
        <p className="text-xs font-semibold uppercase tracking-wide text-brand-600">{t(`articles.categories.${article.category}`)}</p>
        <h2 className="mt-2 text-lg font-bold leading-snug">
          <Link href={`/articles/${article.slug}`} className="hover:text-brand-700">
            {article.title}
          </Link>
        </h2>
        {article.lead && <p className="mt-2 line-clamp-3 text-sm text-ink-soft">{article.lead}</p>}
        <p className="mt-auto pt-4 text-xs text-muted">{formatDate(article.published_at, locale)}</p>
      </div>
    </article>
  );
}
