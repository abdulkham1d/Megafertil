// The transcript of a call: one row per turn with the offset from the call start, the
// speaker, the text, intent/state, the KB number linking to the entry page, the
// retrieval score, the latency and the per-stage latencies when the voice pipeline
// recorded them. Below 768px the same turns are stacked cards (TranscriptCards).
// Pure: it only renders what it is given.
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import type { Turn } from "../../api/types";
import { formatClock, formatOffset, formatScore } from "../../lib/format";
import { NARROW, useMediaQuery } from "../../lib/media";
import { TranscriptCards } from "./TranscriptCards";
import { hasStages, StageList } from "./TranscriptParts";

export function Transcript({ turns }: { turns: Turn[] }) {
  const { t } = useTranslation();
  const narrow = useMediaQuery(NARROW);
  if (turns.length === 0) return <p className="muted">{t("calls.transcriptEmpty")}</p>;
  return narrow ? <TranscriptCards turns={turns} /> : <TranscriptTable turns={turns} />;
}

function TranscriptTable({ turns }: { turns: Turn[] }) {
  const { t } = useTranslation();
  const withStages = turns.some(hasStages);
  return (
    <div className="table-scroll">
      <table className="table transcript" data-testid="transcript" data-layout="table">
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
            {withStages && <th>{t("calls.turn.stages")}</th>}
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
              {withStages && (
                <td className="stages">
                  <StageList stages={turn.stages} />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
