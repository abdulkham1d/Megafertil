import { useTranslation } from "react-i18next";
import { usePageContext } from "vike-react/usePageContext";
import { CallbackBlock } from "#src/features/callback/CallbackBlock";
import type { Locale } from "#src/lib/locale";

export default function Page() {
  const { t } = useTranslation();
  const locale = usePageContext().locale as Locale;
  const steps = t("consultation.steps", { returnObjects: true }) as string[];
  return (
    <div className="container-page grid gap-10 py-10 md:grid-cols-12 md:gap-12 md:py-16">
      <div className="md:col-span-6">
        <h1 className="display-2">{t("consultation.heading")}</h1>
        <p className="mt-4 max-w-[44ch] text-lg text-ink-soft">{t("consultation.intro")}</p>
        <ol className="mt-8">
          {steps.map((step, i) => (
            <li key={step} className="rule grid grid-cols-[2.5rem_1fr] gap-x-3 py-4 first:border-t-0 first:pt-0">
              <span className="font-display text-[1.75rem] font-medium leading-none text-accent" aria-hidden="true">{i + 1}</span>
              <span className="text-base text-ink-soft">{step}</span>
            </li>
          ))}
        </ol>
      </div>
      <div className="md:col-span-5 md:col-start-8">
        <CallbackBlock locale={locale} />
      </div>
    </div>
  );
}
