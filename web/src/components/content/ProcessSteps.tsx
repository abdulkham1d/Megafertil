// "What happens after the test": four steps as a rule-separated list with display
// numerals. On first view the items enter one after another and a hairline draws down
// past the numerals (scaleY, transform only). The step content is the label — no
// "Step 1" tags.
import { m } from "motion/react";
import { useTranslation } from "react-i18next";
import { Reveal, RevealItem } from "#src/components/Reveal";
import { EASE_OUT } from "#src/motion/tokens";

const line = {
  hidden: { scaleY: 0, transition: { duration: 0 } },
  shown: { scaleY: 1, transition: { duration: 1.1, ease: EASE_OUT } },
};

export function ProcessSteps() {
  const { t } = useTranslation();
  const steps = t("home.how.steps", { returnObjects: true }) as { title: string; text: string }[];
  return (
    <div className="relative">
      <Reveal as="ol" stagger testId="process">
        <m.span aria-hidden="true" variants={line} className="absolute top-2 bottom-2 left-[1.25rem] w-px origin-top bg-accent/30 sm:left-[1.75rem]" />
        {steps.map((step, i) => (
          <RevealItem key={step.title} as="li" className="rule grid grid-cols-[3rem_1fr] gap-x-4 py-6 first:border-t-0 first:pt-0 sm:grid-cols-[4rem_1fr] sm:gap-x-6 sm:py-7">
            <span className="relative z-10 inline-block w-max bg-paper pr-2 font-display text-[2rem] font-medium leading-none text-accent sm:text-[2.5rem]" aria-hidden="true">
              {i + 1}
            </span>
            <div>
              <h3 className="text-xl font-semibold">{step.title}</h3>
              <p className="mt-1.5 max-w-[48ch] text-base text-ink-soft">{step.text}</p>
            </div>
          </RevealItem>
        ))}
      </Reveal>
    </div>
  );
}
