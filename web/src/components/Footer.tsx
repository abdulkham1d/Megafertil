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
          {/* each link is a 40px row, a phone tap target; the text keeps its size and colour */}
          <ul className="columns-2 gap-8 text-base">
            {LINKS.map((item) => (
              <li key={item.key} className="flex">
                <Link href={item.href} className="inline-flex min-h-10 items-center text-ink-soft transition-colors duration-150 hover:text-ink">
                  {t(`nav.${item.key}`)}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <div className="text-base text-ink-soft md:col-span-3">
          <p className="text-sm font-semibold text-muted">{t("footer.contacts")}</p>
          {(phone || telegram) && (
            <div className="mt-0.5 flex flex-col items-start">
              {phone && (
                <a href={`tel:${phone.replace(/\s+/g, "")}`} className="inline-flex min-h-10 items-center transition-colors duration-150 hover:text-ink">
                  {phone}
                </a>
              )}
              {telegram && (
                <a href={telegram} rel="noopener" className="inline-flex min-h-10 items-center transition-colors duration-150 hover:text-ink">
                  Telegram
                </a>
              )}
            </div>
          )}
          {/* the 40px rows above already hold half of the old 12px gap */}
          <p className={phone || telegram ? "mt-1.5" : "mt-3"}>{t("footer.maker", { maker })}</p>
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
