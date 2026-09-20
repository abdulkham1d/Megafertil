// The result screen: the KB texts the routing engine named, the Q9 line for product
// results, the CTA that matches the verdict (never an order button on specialist or
// hard-stop results — CLAUDE.md rules 3 and 8), then the Ha / Yo'q question.
import type { MutableRefObject } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "#src/components/Link";
import type { TestResult } from "#src/lib/api";

interface ResultViewProps {
  result: TestResult;
  onWantsContact: (yes: boolean) => void;
  decided?: "yes" | "no" | null;
  headingRef?: MutableRefObject<HTMLElement | null>;
}

export function ResultView({ result, onWantsContact, decided = null, headingRef }: ResultViewProps) {
  const { t } = useTranslation();
  return (
    <div data-testid="test-result">
      <p className="text-sm font-semibold text-muted">{t("test.result.title")}</p>
      <h1
        className="mt-1 text-2xl font-bold outline-none md:text-3xl"
        tabIndex={-1}
        ref={(el) => {
          if (headingRef) headingRef.current = el;
        }}
      >
        {result.title}
      </h1>
      <div className="prose-site mt-4 text-lg">
        {result.paragraphs.map((p, i) => (
          <p key={i}>{p}</p>
        ))}
        {result.no_guarantee && <p className="mt-4 font-medium text-ink">{result.no_guarantee}</p>}
      </div>
      <p className="mt-4 text-sm text-muted">{t("test.result.disclaimer")}</p>

      <div className="mt-6 flex flex-col gap-3 sm:flex-row">
        {result.cta === "product" && (
          <Link href="/order" className="btn-primary" data-testid="cta-order">{t("cta.order")}</Link>
        )}
        <Link href="/megafertil" className="btn-secondary" data-testid="cta-learn">{t("cta.learnMore")}</Link>
      </div>

      {decided === null ? (
        <div className="card mt-8 p-5" role="group" aria-labelledby="wants-contact">
          <p id="wants-contact" className="text-lg font-semibold">{t("test.result.question")}</p>
          <div className="mt-4 grid grid-cols-2 gap-3">
            <button type="button" className="btn-primary" onClick={() => onWantsContact(true)} data-testid="contact-yes">
              {t("test.result.yes")}
            </button>
            <button type="button" className="btn-secondary" onClick={() => onWantsContact(false)} data-testid="contact-no">
              {t("test.result.no")}
            </button>
          </div>
        </div>
      ) : decided === "no" ? (
        <p className="mt-8 text-ink-soft" data-testid="declined">{t("test.contact.declined")}</p>
      ) : null}
    </div>
  );
}
