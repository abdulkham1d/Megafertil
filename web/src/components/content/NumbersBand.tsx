// The KB's own numbers as an editorial figure strip (design pass 3): three capsules a day
// (Q72), 400 mcg Quatrefolic in the daily dose (composition), a 3–6 month course (goal),
// 15 questions in the test. Figures count up on first view; the copy names the source.
import { useTranslation } from "react-i18next";
import { Reveal, RevealItem } from "#src/components/Reveal";
import { Counter } from "#src/motion/Counter";

interface Figure {
  value: number;
  prefix?: string;
  suffix?: string;
  label: string;
}

export function NumbersBand() {
  const { t } = useTranslation();
  const figures = t("home.numbers.items", { returnObjects: true }) as Figure[];
  return (
    <section aria-label={t("home.numbers.label")} className="container-page py-10 md:py-14">
      <Reveal as="ul" stagger className="grid grid-cols-2 gap-x-6 gap-y-10 border-y border-line py-8 md:grid-cols-4 md:py-12" testId="numbers">
        {figures.map((f) => (
          <RevealItem key={f.label} as="li">
            <p className="whitespace-nowrap font-display text-[3rem] leading-none text-ink md:text-[4.5rem]">
              <Counter value={f.value} prefix={f.prefix ?? ""} />
              {f.suffix && <span className="ml-1 font-sans text-lg font-medium text-ink-soft md:text-xl">{f.suffix}</span>}
            </p>
            <p className="mt-3 max-w-[18ch] text-sm text-ink-soft md:text-base">{f.label}</p>
          </RevealItem>
        ))}
      </Reveal>
      <p className="mt-4 text-sm text-muted">{t("home.numbers.source")}</p>
    </section>
  );
}
