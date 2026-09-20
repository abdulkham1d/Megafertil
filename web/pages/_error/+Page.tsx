import { useTranslation } from "react-i18next";
import { usePageContext } from "vike-react/usePageContext";
import { Link } from "#src/components/Link";

export default function Page() {
  const { t } = useTranslation();
  const { is404 } = usePageContext();
  return (
    <div className="container-page py-24 md:py-40">
      <h1 className="display-2">{is404 ? t("notFound.title") : t("error.title")}</h1>
      <p className="mt-4 text-lg text-ink-soft">{is404 ? t("notFound.text") : t("error.text")}</p>
      <Link href="/" className="btn-primary mt-8">{t("notFound.home")}</Link>
    </div>
  );
}
