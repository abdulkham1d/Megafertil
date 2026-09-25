// The calls list on a phone: one card per call instead of the 11-column table. The
// number and date are the link; it stretches over the whole card so any tap opens the
// call. Pure: it only renders what it is given.
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import type { CallListItem } from "../../api/types";
import { Badge } from "../../components/common";
import { formatDateTime, formatDuration } from "../../lib/format";

export function CallCards({ calls }: { calls: CallListItem[] }) {
  const { t } = useTranslation();
  if (calls.length === 0) {
    return (
      <p className="cards-empty" data-testid="calls-cards">
        <strong>{t("common.nothingFound")}</strong>
        {t("common.emptyHint")}
      </p>
    );
  }
  return (
    <ul className="cards" data-testid="calls-cards">
      {calls.map((c) => (
        <li key={c.id} className="card" data-call-id={c.id}>
          <div className="card-top">
            <Link to={`/calls/${c.id}`} className="card-link">
              <b>#{c.id}</b> <span className="muted">{formatDateTime(c.started_at)}</span>
            </Link>
            {c.has_recording && (
              <span className="rec-dot" title={t("calls.card.recording")}>
                <span className="sr-only">{t("calls.card.recording")}</span>
              </span>
            )}
          </div>
          <div className="card-line">
            <span className="mono">{c.caller_number}</span>
          </div>
          <div className="card-line muted small">
            {t(`enums.direction.${c.direction}`)} · {t(`enums.language.${c.language_detected}`)}
            {c.duration_s !== null && ` · ${formatDuration(c.duration_s)}`} ·{" "}
            {t("calls.card.turns", { count: c.turns_count })}
          </div>
          <div className="card-badges">
            <Badge tone={c.outcome.startsWith("escalate") ? "warn" : "info"}>
              {t(`enums.outcome.${c.outcome}`)}
            </Badge>
            {c.has_escalation && (
              <Badge tone={c.open_escalations > 0 ? "warn" : "neutral"}>
                {c.open_escalations > 0 ? t("calls.card.escalationOpen") : t("calls.card.escalationResolved")}
              </Badge>
            )}
          </div>
          {c.lead_name && (
            <div className="card-line small">
              <span className="muted">{t("calls.columns.lead")}:</span> {c.lead_name}
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}
