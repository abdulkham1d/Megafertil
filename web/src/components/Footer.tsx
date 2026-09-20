import { useTranslation } from "react-i18next";
import { Link } from "./Link";

const LINKS: {
  key: "product" | "test" | "consultation" | "articles" | "faq" | "order";
  href: string;
}[] = [
  { key: "product", href: "/megafertil" },
  { key: "test", href: "/test" },
  { key: "consultation", href: "/consultation" },
  { key: "articles", href: "/articles" },
  { key: "faq", href: "/faq" },
  { key: "order", href: "/order" },
];

export function Footer({ phone, telegram }: { phone?: string; telegram?: string }) {
  const { t } = useTranslation();
  const maker = t("brand.maker");
  return (
    <footer className="mt-20 border-t border-ink">
      <div className="container-page grid gap-10 py-12 md:grid-cols-12 md:gap-8 md:py-16">
        <div className="md:col-span-5">
          <p className="font-display text-[2rem] font-medium leading-none text-ink">{t("brand.site")}</p>
          <p className="mt-3 max-w-[36ch] text-base text-ink-soft">{t("brand.tagline")}</p>
        </div>
        <nav aria-label="Footer" className="md:col-span-4">
          <ul className="columns-2 gap-8 text-base">
            {LINKS.map((item) => (
              <li key={item.key} className="py-1">
                <Link href={item.href} className="text-ink-soft transition-colors duration-150 hover:text-ink">
                  {t(`nav.${item.key}`)}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <div className="text-base text-ink-soft md:col-span-3">
          <p className="text-sm font-semibold text-muted">{t("footer.contacts")}</p>
          {phone && (
            <p className="mt-2">
              <a href={`tel:${phone.replace(/\s+/g, "")}`} className="transition-colors duration-150 hover:text-ink">
                {phone}
              </a>
            </p>
          )}
          {telegram && (
            <p className="mt-1">
              <a href={telegram} rel="noopener" className="transition-colors duration-150 hover:text-ink">
                Telegram
              </a>
            </p>
          )}
          <p className="mt-3">{t("footer.maker", { maker })}</p>
        </div>
      </div>
      <div className="border-t border-line">
        <div className="container-page flex flex-col gap-2 py-5 text-sm text-muted md:flex-row md:justify-between">
          <p className="max-w-[70ch]">{t("footer.legal")}</p>
          <p className="shrink-0">{t("footer.rights", { year: new Date().getFullYear(), maker })}</p>
        </div>
      </div>
    </footer>
  );
}
