import { useTranslation } from "react-i18next";
import { usePageContext } from "vike-react/usePageContext";
import { CallbackBlock } from "#src/features/callback/CallbackBlock";
import type { Locale } from "#src/lib/locale";

export default function Page() {
  const { t } = useTranslation();
  const locale = usePageContext().locale as Locale;
  const steps = t("consultation.steps", { returnObjects: true }) as string[];
  return (
    <div className="container-page grid gap-8 py-8 md:grid-cols-12 md:py-12">
      <div className="md:col-span-6">
        <h1 className="text-3xl font-bold md:text-4xl">{t("consultation.heading")}</h1>
        <p className="mt-3 text-lg text-ink-soft">{t("consultation.intro")}</p>
        <ol className="mt-6 space-y-3">
          {steps.map((step, i) => (
            <li key={step} className="flex gap-3">
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-100 text-sm font-bold text-brand-700">{i + 1}</span>
              <span className="text-ink-soft">{step}</span>
            </li>
          ))}
        </ol>
      </div>
      <div className="md:col-span-6">
        <CallbackBlock locale={locale} />
      </div>
    </div>
  );
}
