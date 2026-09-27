// The result screen: the KB texts the routing engine named, the Q9 line for product
// results, then the Ha / Yo'q question as the one primary action (on a phone it must be
// reached before any link away), then the CTA that matches the verdict: an order only on
// product results (rule 8), the product page on product and specialist results, and no
// link to the product at all after a hard-stop (cta "consult", rule 3). After «Ha» the
// contact form takes the question's place. The title, the KB paragraphs and the Q9 line are
// the API's approved text, shown verbatim: they carry data-verbatim.
import type { MutableRefObject, ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "#src/components/Link";
import type { TestResult } from "#src/lib/api";

/** An order link: product results only (they carry the Q9 no-guarantee line, rule 8). */
export const offersOrder = (cta: TestResult["cta"]) => cta === "product";

/** A link to the product page: never on "consult" (a hard-stop or escalation, rule 3). Specialist
 * verdicts are routing rows, not hard-stops; whether they keep it is open (owner decision D32). */
export const offersProductPage = (cta: TestResult["cta"]) => cta === "product" || cta === "specialist";

interface ResultViewProps {
  result: TestResult;
  onWantsContact: (yes: boolean) => void;
  decided?: "yes" | "no" | null;
  headingRef?: MutableRefObject<HTMLElement | null>;
  /** The «Yo'q» confirmation; the wizard focuses it so it is announced where the card was. */
  declinedRef?: MutableRefObject<HTMLElement | null>;
  /** Rendered in place of the Ha / Yo'q card once the visitor said «Ha». */
  contact?: ReactNode;
}

export function ResultView({ result, onWantsContact, decided = null, headingRef, declinedRef, contact = null }: ResultViewProps) {
  const { t } = useTranslation();
  return (
    <div data-testid="test-result">
      <p className="text-sm font-semibold text-muted">{t("test.result.title")}</p>
      <h1
        className="display-2 mt-2 outline-none"
        data-verbatim=""
        tabIndex={-1}
        ref={(el) => {
          if (headingRef) headingRef.current = el;
        }}
      >
        {result.title}
      </h1>
      <div className="prose-site mt-4 text-lg">
        {result.paragraphs.map((p, i) => (
          <p key={i} data-verbatim="">{p}</p>
        ))}
        {result.no_guarantee && <p className="mt-4 font-medium text-ink" data-verbatim="">{result.no_guarantee}</p>}
      </div>
      <p className="mt-4 text-sm text-muted">{t("test.result.disclaimer")}</p>

      {decided === null ? (
        <div className="card mt-8 border-2 border-accent p-5 md:p-6" role="group" aria-labelledby="wants-contact" data-testid="contact-question">
          <p id="wants-contact" className="text-xl font-semibold">{t("test.result.question")}</p>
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
        <p
          className="mt-8 text-ink-soft outline-none"
          data-testid="declined"
          role="status"
          tabIndex={-1}
          ref={(el) => {
            if (declinedRef) declinedRef.current = el;
          }}
        >
          {t("test.contact.declined")}
        </p>
      ) : (
        contact
      )}

      {offersProductPage(result.cta) && (
        <div className="mt-8 flex flex-col gap-3 sm:flex-row" data-testid="result-ctas">
          {offersOrder(result.cta) && (
            <Link href="/order" className="btn-secondary" data-testid="cta-order">{t("cta.order")}</Link>
          )}
          <Link href="/megafertil" className="btn-ghost" data-testid="cta-learn">{t("cta.learnMore")}</Link>
        </div>
      )}
    </div>
  );
}
