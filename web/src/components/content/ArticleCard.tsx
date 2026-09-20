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
    <article className="flex h-full flex-col">
      {article.cover ? (
        <img src={article.cover} alt="" loading="lazy" width={800} height={600} className="photo aspect-[4/3] w-full" />
      ) : (
        <div className="photo aspect-[4/3] w-full border border-line bg-surface" aria-hidden="true" />
      )}
      <div className="flex flex-1 flex-col pt-4">
        <p className="text-sm text-muted">
          {t(`articles.categories.${article.category}`)} · {formatDate(article.published_at, locale)}
        </p>
        <h2 className="mt-2 font-display text-xl font-medium leading-snug">
          <Link href={`/articles/${article.slug}`} className="hover:text-accent">
            {article.title}
          </Link>
        </h2>
        {article.lead && <p className="mt-2 line-clamp-3 text-base text-ink-soft">{article.lead}</p>}
      </div>
    </article>
  );
}
