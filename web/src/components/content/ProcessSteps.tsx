// "What happens after the test": four steps as a rule-separated list with display
// numerals, staggered into view (Reveal). The step content is the label — no "Step 1" tags.
import type { CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import { Reveal } from "#src/components/Reveal";

export function ProcessSteps() {
  const { t } = useTranslation();
  const steps = t("home.how.steps", { returnObjects: true }) as {
    title: string;
    text: string;
  }[];
  return (
    <Reveal as="ol" stagger={50} testId="process">
      {steps.map((step, i) => (
        <li key={step.title} className="rule grid grid-cols-[3rem_1fr] gap-x-4 py-6 first:border-t-0 first:pt-0 sm:grid-cols-[4rem_1fr] sm:gap-x-6 sm:py-7" style={{ "--i": i } as CSSProperties}>
          <span className="font-display text-[2rem] font-medium leading-none text-accent sm:text-[2.5rem]" aria-hidden="true">
            {i + 1}
          </span>
          <div>
            <h3 className="text-xl font-semibold">{step.title}</h3>
            <p className="mt-1.5 max-w-[48ch] text-base text-ink-soft">{step.text}</p>
          </div>
        </li>
      ))}
    </Reveal>
  );
}
