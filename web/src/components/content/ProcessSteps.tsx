// "What happens next": the four steps of the service as a numbered 2x2 grid with
// display numerals. The step content is the label (skill §9.F: no "Step 1" tags).
import { useTranslation } from "react-i18next";

export function ProcessSteps() {
  const { t } = useTranslation();
  const steps = t("home.how.steps", { returnObjects: true }) as { title: string; text: string }[];
  return (
    <ol className="grid gap-x-12 gap-y-8 md:grid-cols-2" data-testid="process">
      {steps.map((step, i) => (
        <li key={step.title} className="grid grid-cols-[auto_1fr] gap-x-5 border-t border-line pt-5">
          <span className="step-number" aria-hidden="true">
            {i + 1}
          </span>
          <div className="pt-2">
            <h3 className="text-xl font-bold">{step.title}</h3>
            <p className="mt-1 text-ink-soft">{step.text}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}
