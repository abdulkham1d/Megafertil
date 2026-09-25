// The transcript on a phone: one stacked card per turn instead of the 10-column table.
// The head line carries speaker, language, offset and turn number; the text gets the
// full width; intent, state, the KB number (a link), score and latency follow as small
// chips; the per-stage latencies fold behind a disclosure. Pure.
import type { ReactNode } from "react";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import type { Turn } from "../../api/types";
import { formatClock, formatOffset, formatScore } from "../../lib/format";
import { hasStages, StageList } from "./TranscriptParts";

/** A chip whose label is read out but not shown (the value says enough on screen). */
function Chip({ label, className = "", children }: { label: string; className?: string; children: ReactNode }) {
  return (
    <span className={`chip ${className}`} title={label}>
      <span className="sr-only">{label}: </span>
      <span>{children}</span>
    </span>
  );
}

function TurnChips({ turn }: { turn: Turn }) {
  const { t } = useTranslation();
  return (
    <div className="chips">
      {turn.intent && <Chip label={t("calls.turn.intent")}>{t(`enums.intent.${turn.intent}`)}</Chip>}
      <Chip label={t("calls.turn.state")} className="chip-state">
        {t(`enums.state.${turn.state}`)}
      </Chip>
      {turn.kb_number !== null ? (
        <Link
          to={`/kb/${turn.kb_number}`}
          className="chip chip-kb"
          title={t("calls.turn.openEntry", { number: turn.kb_number })}
        >
          Q{turn.kb_number}
        </Link>
      ) : (
        turn.speaker === "agent" && (
          <span className="chip">
            <span className="chip-label">{t("calls.turn.kb")}</span> <span>{t("common.dash")}</span>
          </span>
        )
      )}
      {turn.retrieval_score !== null && (
        <span className="chip">
          <span className="chip-label">{t("calls.turn.scoreShort")}</span> <span>{formatScore(turn.retrieval_score)}</span>
        </span>
      )}
      {turn.latency_ms !== null && (
        <Chip label={t("calls.turn.latency")}>{`${turn.latency_ms} ${t("common.ms")}`}</Chip>
      )}
    </div>
  );
}

export function TranscriptCards({ turns }: { turns: Turn[] }) {
  const { t } = useTranslation();
  return (
    <ol className="turns" data-testid="transcript" data-layout="cards">
      {turns.map((turn) => (
        <li key={turn.idx} className={`turn turn-${turn.speaker}`} data-idx={turn.idx}>
          <div className="turn-head">
            <b>{t(`enums.speaker.${turn.speaker}`)}</b>
            <span className="muted small">{t(`enums.language.${turn.lang}`)}</span>
            <span className="mono muted" title={formatClock(turn.ts)}>
              {formatOffset(turn.offset_s)}
            </span>
            <span className="turn-idx muted small">#{turn.idx}</span>
          </div>
          <p className="turn-text">{turn.text}</p>
          <TurnChips turn={turn} />
          {hasStages(turn) && (
            <details className="turn-stages">
              <summary>
                {t("calls.turn.stages")}
                {turn.stages.interrupted_after_ms !== undefined && (
                  <span className="stage-interrupted"> · {t("calls.stages.interrupted_after_ms")}</span>
                )}
              </summary>
              <div className="stages">
                <StageList stages={turn.stages} />
              </div>
            </details>
          )}
        </li>
      ))}
    </ol>
  );
}
