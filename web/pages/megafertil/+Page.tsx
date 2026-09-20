import { useTranslation } from "react-i18next";

export default function Page() {
  const { t } = useTranslation();
  return (
    <div className="container-page py-12">
      <h1 className="text-3xl font-bold md:text-4xl">{t("product.sections.what")}</h1>
    </div>
  );
}
