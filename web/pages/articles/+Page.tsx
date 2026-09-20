// Content centre (TZ §16): published articles per language, category filter, pager.
import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { usePageContext } from "vike-react/usePageContext";
import { Link } from "#src/components/Link";
import { ArticleCard } from "#src/components/content/ArticleCard";
import { ARTICLE_CATEGORIES, ARTICLES_PAGE_SIZE } from "#src/lib/content";
import type { Data } from "./+data";

export default function Page() {
  const { t } = useTranslation();
  const { page, category } = useData<Data>();
  const { urlPathname } = usePageContext();
  const pages = Math.max(1, Math.ceil(page.total / ARTICLES_PAGE_SIZE));
  const href = (cat: string | null, n = 1) => {
    const params = new URLSearchParams();
    if (cat) params.set("category", cat);
    if (n > 1) params.set("page", String(n));
    const q = params.toString();
    return q ? `${urlPathname}?${q}` : urlPathname;
  };

  return (
    <div className="container-page py-10 md:py-16">
      <h1 className="text-3xl font-bold tracking-tight md:text-4xl">{t("articles.heading")}</h1>
      <p className="mt-3 max-w-[65ch] text-ink-soft">{t("articles.description")}</p>

      <nav aria-label={t("articles.categoriesLabel")} className="mt-6 flex gap-2 overflow-x-auto pb-2">
        <Link href={href(null)} className={chip(category === null)} aria-current={category === null ? "page" : undefined}>
          {t("articles.categories.all")}
        </Link>
        {ARTICLE_CATEGORIES.map((cat) => (
          <Link key={cat} href={href(cat)} className={chip(category === cat)} aria-current={category === cat ? "page" : undefined}>
            {t(`articles.categories.${cat}`)}
          </Link>
        ))}
      </nav>

      {page.items.length === 0 ? (
        <p className="mt-10 text-muted" data-testid="articles-empty">
          {t("articles.empty")}
        </p>
      ) : (
        <ul className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3" data-testid="articles">
          {page.items.map((article) => (
            <li key={article.slug}>
              <ArticleCard article={article} />
            </li>
          ))}
        </ul>
      )}

      {pages > 1 && (
        <nav aria-label={t("articles.pager")} className="mt-10 flex items-center justify-center gap-2">
          {Array.from({ length: pages }, (_, i) => i + 1).map((n) => (
            <Link key={n} href={href(category, n)} className={chip(n === page.page)} aria-current={n === page.page ? "page" : undefined}>
              {n}
            </Link>
          ))}
        </nav>
      )}
    </div>
  );
}

function chip(active: boolean): string {
  return (
    "shrink-0 rounded-full border px-4 py-2 text-sm font-medium transition-colors " +
    (active ? "border-brand-600 bg-brand-600 text-white" : "border-line-strong bg-surface text-ink-soft hover:border-brand-300")
  );
}
