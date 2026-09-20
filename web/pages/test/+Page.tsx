import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { usePageContext } from "vike-react/usePageContext";
import { TestWizard } from "#src/features/test/TestWizard";
import { CallbackBlock } from "#src/features/callback/CallbackBlock";
import type { Locale } from "#src/lib/locale";
import type { Data } from "./+data";

export default function Page() {
  const { t } = useTranslation();
  const { definition } = useData<Data>();
  const locale = usePageContext().locale as Locale;
  return (
    <div className="container-page max-w-3xl py-8 md:py-12">
      {definition.available ? (
        <TestWizard definition={definition} locale={locale} />
      ) : (
        <div>
          <h1 className="text-2xl font-bold md:text-3xl">{t("test.name")}</h1>
          <p className="mt-3 text-ink-soft">{t("test.draftNote")}</p>
          <div className="mt-6">
            <CallbackBlock locale={locale} />
          </div>
        </div>
      )}
    </div>
  );
}
