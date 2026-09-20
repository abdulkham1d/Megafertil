// The transcript table of a call: one row per turn with the offset from the call
// start, the speaker, the text, intent/state, the KB number linking to the entry page,
// the retrieval score, the latency and the per-stage latencies when the voice pipeline
// recorded them. Pure: it only renders what it is given.
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { STAGE_KEYS } from "../../api/types";
import type { Turn } from "../../api/types";
import { formatClock, formatOffset, formatScore } from "../../lib/format";

export function Transcript({ turns }: { turns: Turn[] }) {
  const { t } = useTranslation();
  if (turns.length === 0) return <p className="muted">{t("calls.transcriptEmpty")}</p>;
  const hasStages = turns.some((turn) => Object.keys(turn.stages).length > 0);
  return (
    <table className="table transcript" data-testid="transcript">
      <thead>
        <tr>
          <th className="num">{t("calls.turn.idx")}</th>
          <th>{t("calls.turn.time")}</th>
          <th>{t("calls.turn.speaker")}</th>
          <th className="text">{t("calls.turn.text")}</th>
          <th>{t("calls.turn.intent")}</th>
          <th>{t("calls.turn.state")}</th>
          <th>{t("calls.turn.kb")}</th>
          <th className="num">{t("calls.turn.score")}</th>
          <th className="num">{t("calls.turn.latency")}</th>
          {hasStages && <th>{t("calls.turn.stages")}</th>}
        </tr>
      </thead>
      <tbody>
        {turns.map((turn) => (
          <tr key={turn.idx} className={`turn-${turn.speaker}`} data-idx={turn.idx}>
            <td className="num">{turn.idx}</td>
            <td className="mono" title={formatClock(turn.ts)}>
              {formatOffset(turn.offset_s)}
            </td>
            <td className="speaker">
              {t(`enums.speaker.${turn.speaker}`)}
              <span className="muted small"> {t(`enums.language.${turn.lang}`)}</span>
            </td>
            <td className="text">{turn.text}</td>
            <td className="muted small">{turn.intent ? t(`enums.intent.${turn.intent}`) : ""}</td>
            <td className="small">{t(`enums.state.${turn.state}`)}</td>
            <td className="kb">
              {turn.kb_number !== null ? (
                <Link
                  to={`/kb/${turn.kb_number}`}
                  title={t("calls.turn.openEntry", { number: turn.kb_number })}
                >
                  Q{turn.kb_number}
                </Link>
              ) : turn.speaker === "agent" ? (
                <span className="muted">{t("common.dash")}</span>
              ) : null}
            </td>
            <td className="num">{formatScore(turn.retrieval_score)}</td>
            <td className="num">
              {turn.latency_ms !== null ? `${turn.latency_ms} ${t("common.ms")}` : ""}
            </td>
            {hasStages && (
              <td className="stages">
                {STAGE_KEYS.filter((key) => turn.stages[key] !== undefined).map((key) => (
                  <span
                    key={key}
                    className={`stage ${key === "interrupted_after_ms" ? "stage-interrupted" : ""}`}
                    title={
                      key === "interrupted_after_ms"
                        ? t("calls.turn.interrupted", { ms: turn.stages[key] })
                        : undefined
                    }
                  >
                    {t(`calls.stages.${key}`)} {turn.stages[key]}
                  </span>
                ))}
              </td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
