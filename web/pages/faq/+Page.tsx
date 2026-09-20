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
      <h1 className="display-2">{t("faq.heading")}</h1>
      <p className="mt-4 max-w-[56ch] text-lg text-ink-soft">{t("faq.intro")}</p>
      <div className="mt-10">
        <Faq items={faq} emptyText={t("faq.empty")} />
      </div>
      <div className="mt-12 flex flex-col gap-4 sm:flex-row sm:items-center sm:gap-6">
        <Link href="/test" className="btn-primary">{t("cta.test")}</Link>
        <Link href="/consultation" className="link">{t("cta.consult")}</Link>
      </div>
    </div>
  );
}
