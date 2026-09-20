import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { Link } from "#src/components/Link";
import { Faq } from "#src/components/content/Faq";
import type { Data } from "./+data";

export default function Page() {
  const { t } = useTranslation();
  const { faq } = useData<Data>();
  return (
    <div className="container-page max-w-3xl py-10 md:py-16">
      <h1 className="text-3xl font-bold tracking-tight md:text-4xl">{t("faq.heading")}</h1>
      <p className="mt-3 text-ink-soft">{t("faq.intro")}</p>
      <div className="mt-8">
        <Faq items={faq} emptyText={t("faq.empty")} />
      </div>
      <div className="mt-10 flex flex-col gap-3 sm:flex-row">
        <Link href="/test" className="btn-primary">{t("cta.test")}</Link>
        <Link href="/consultation" className="btn-secondary">{t("cta.consult")}</Link>
      </div>
    </div>
  );
}
