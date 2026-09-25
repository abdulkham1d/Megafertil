// The summary line over the KB list: how many entries, how many wait for review, how
// many have each language approved. Each count is one plural-aware string with the
// number in bold inside it (i18next _one/_few/_many/_other), so "1 запись", "2 записи",
// "5 записей" read right and a translation may put the number where its grammar wants.
import { Trans } from "react-i18next";
import type { KbMeta } from "../../api/types";

type Counts = KbMeta["counts"];

const ITEMS: { field: keyof Counts; key: string }[] = [
  { field: "total", key: "kb.counts.total" },
  { field: "needs_review", key: "kb.counts.needsReview" },
  { field: "approved", key: "kb.counts.approved" },
  { field: "uz_draft", key: "kb.counts.uzDraft" },
  { field: "uz_approved", key: "kb.counts.uzApproved" },
];

export function KbCounts({ counts }: { counts: Counts }) {
  return (
    <div className="counts" data-testid="kb-counts">
      {ITEMS.map(({ field, key }) => (
        <span key={field} data-testid={`kb-count-${field}`}>
          <Trans i18nKey={key} count={counts[field]} components={{ b: <b /> }} />
        </span>
      ))}
    </div>
  );
}
