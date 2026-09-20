import { useTranslation } from "react-i18next";
import { usePageContext } from "vike-react/usePageContext";
import { Link } from "#src/components/Link";

export default function Page() {
  const { t } = useTranslation();
  const { is404 } = usePageContext();
  return (
    <div className="container-page py-24 text-center">
      <h1 className="text-3xl font-bold">{is404 ? t("notFound.title") : t("error.title")}</h1>
      <p className="mt-3 text-ink-soft">{is404 ? t("notFound.text") : t("error.text")}</p>
      <Link href="/" className="btn-primary mt-8">{t("notFound.home")}</Link>
    </div>
  );
}
