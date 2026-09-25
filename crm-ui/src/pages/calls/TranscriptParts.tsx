// Pieces the transcript table and the phone turn cards share.
import { useTranslation } from "react-i18next";
import { STAGE_KEYS } from "../../api/types";
import type { Turn } from "../../api/types";

export function hasStages(turn: Turn): boolean {
  return Object.keys(turn.stages).length > 0;
}

/** The per-stage latencies the voice pipeline recorded, the interruption in red. */
export function StageList({ stages }: { stages: Turn["stages"] }) {
  const { t } = useTranslation();
  return (
    <>
      {STAGE_KEYS.filter((key) => stages[key] !== undefined).map((key) => (
        <span
          key={key}
          className={`stage ${key === "interrupted_after_ms" ? "stage-interrupted" : ""}`}
          title={key === "interrupted_after_ms" ? t("calls.turn.interrupted", { ms: stages[key] }) : undefined}
        >
          {t(`calls.stages.${key}`)} {stages[key]}
        </span>
      ))}
    </>
  );
}
