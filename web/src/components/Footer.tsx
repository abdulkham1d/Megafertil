import { useTranslation } from "react-i18next";
import { Link } from "./Link";

export function Footer({ phone, telegram }: { phone?: string; telegram?: string }) {
  const { t } = useTranslation();
  const maker = t("brand.maker");
  return (
    <footer className="mt-16 border-t border-line bg-surface">
      <div className="container-page grid gap-8 py-10 md:grid-cols-3">
        <div>
          <p className="text-lg font-extrabold text-brand-800">{t("brand.site")}</p>
          <p className="mt-2 max-w-xs text-sm text-muted">{t("brand.tagline")}</p>
        </div>
        <nav aria-label="Footer" className="flex flex-col gap-2 text-sm">
          <Link href="/megafertil" className="text-ink-soft hover:text-brand-700">{t("nav.product")}</Link>
          <Link href="/test" className="text-ink-soft hover:text-brand-700">{t("nav.test")}</Link>
          <Link href="/articles" className="text-ink-soft hover:text-brand-700">{t("nav.articles")}</Link>
          <Link href="/faq" className="text-ink-soft hover:text-brand-700">{t("nav.faq")}</Link>
          <Link href="/order" className="text-ink-soft hover:text-brand-700">{t("nav.order")}</Link>
        </nav>
        <div className="text-sm text-ink-soft">
          <p className="font-semibold">{t("footer.contacts")}</p>
          {phone && (
            <p className="mt-2">
              <a href={`tel:${phone.replace(/\s+/g, "")}`} className="hover:text-brand-700">{phone}</a>
            </p>
          )}
          {telegram && (
            <p className="mt-1">
              <a href={telegram} rel="noopener" className="hover:text-brand-700">Telegram</a>
            </p>
          )}
          <p className="mt-3 text-muted">{t("footer.maker", { maker })}</p>
        </div>
      </div>
      <div className="border-t border-line">
        <div className="container-page flex flex-col gap-2 py-4 text-xs text-muted md:flex-row md:justify-between">
          <p>{t("footer.legal")}</p>
          <p>{t("footer.rights", { year: new Date().getFullYear(), maker })}</p>
        </div>
      </div>
    </footer>
  );
}
