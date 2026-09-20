// The review form of one KB entry: Russian text read-only on the left, the Uzbek
// draft editor on the right, and the four actions gated by `entry.can` (the server
// checks the permissions again). Pure: everything it changes goes through callbacks.
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { KbEntry, UzDraft } from "../../api/types";
import { Badge } from "../../components/common";

export interface EntryEditorProps {
  entry: KbEntry;
  busy: boolean;
  onSaveDraft: (draft: UzDraft) => void;
  onApproveUz: () => void;
  onApproveRu: () => void;
  onClearReview: () => void;
}

export function EntryEditor({
  entry,
  busy,
  onSaveDraft,
  onApproveUz,
  onApproveRu,
  onClearReview,
}: EntryEditorProps) {
  const { t } = useTranslation();
  const [questionUz, setQuestionUz] = useState(entry.question_uz);
  const [answerUz, setAnswerUz] = useState(entry.answer_uz);

  // Sync when the server returns new text (after a save or a navigation).
  useEffect(() => {
    setQuestionUz(entry.question_uz);
    setAnswerUz(entry.answer_uz);
  }, [entry.number, entry.question_uz, entry.answer_uz]);

  const dirty = questionUz !== entry.question_uz || answerUz !== entry.answer_uz;
  const hasUzText = questionUz.trim() !== "" && answerUz.trim() !== "";
  const canSave = entry.can.draft_uz && dirty && !busy;
  const canApproveUz =
    entry.can.approve_uz && hasUzText && !dirty && entry.uz_status !== "approved" && !busy;
  const canApproveRu = entry.can.approve && !entry.approved && !busy;
  const canClear = entry.can.clear_needs_review && entry.needs_review && !busy;

  function save() {
    if (canSave) onSaveDraft({ question_uz: questionUz, answer_uz: answerUz });
  }

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        save();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  function approveUzHint(): string | undefined {
    if (!entry.can.approve_uz) return t("kb.actions.adminOnly");
    if (entry.uz_status === "approved" && !dirty) return t("kb.actions.alreadyApprovedUz");
    if (!hasUzText) return t("kb.actions.approveUzNeedsText");
    if (dirty) return t("common.unsavedChanges");
    return undefined;
  }

  return (
    <div className="editor">
      <div className="entry-grid">
        <section className="panel" aria-labelledby="ru-title">
          <h2 id="ru-title">
            {t("kb.russian")}{" "}
            {entry.approved ? (
              <Badge tone="ok">{t("kb.badges.approved")}</Badge>
            ) : (
              <Badge tone="neutral">{t("kb.badges.notApproved")}</Badge>
            )}
          </h2>
          {entry.needs_review && (
            <div className="note" role="note" data-testid="review-note">
              <b>{t("kb.reviewNote")}</b>
              <p>{entry.review_note || t("kb.reviewNoteEmpty")}</p>
            </div>
          )}
          <label className="field-label">{t("kb.question")}</label>
          <div className="readonly" data-testid="question-ru">
            {entry.question_ru}
          </div>
          <label className="field-label">{t("kb.answer")}</label>
          <div className="readonly" data-testid="answer-ru">
            {entry.answer_ru}
          </div>
          <p className="muted small">{t("kb.readOnlyHint")}</p>
        </section>

        <section className="panel" aria-labelledby="uz-title">
          <h2 id="uz-title">
            {t("kb.uzbek")}{" "}
            <Badge
              tone={
                entry.uz_status === "approved" ? "ok" : entry.uz_status === "draft" ? "info" : "neutral"
              }
            >
              {t(`enums.uzStatus.${entry.uz_status}`)}
            </Badge>
            {dirty && <Badge tone="warn">{t("common.unsavedChanges")}</Badge>}
          </h2>
          <label className="field-label" htmlFor="question-uz">
            {t("kb.question")}
          </label>
          <textarea
            id="question-uz"
            rows={4}
            value={questionUz}
            placeholder={t("kb.questionUzPlaceholder")}
            readOnly={!entry.can.draft_uz}
            onChange={(e) => setQuestionUz(e.target.value)}
          />
          <label className="field-label" htmlFor="answer-uz">
            {t("kb.answer")}
          </label>
          <textarea
            id="answer-uz"
            rows={10}
            value={answerUz}
            placeholder={t("kb.answerUzPlaceholder")}
            readOnly={!entry.can.draft_uz}
            onChange={(e) => setAnswerUz(e.target.value)}
          />
          {entry.uz_approved_by && entry.uz_approved_at && (
            <p className="muted small">
              {t("kb.uzApprovedBy", {
                user: entry.uz_approved_by,
                at: new Date(entry.uz_approved_at).toLocaleString("ru-RU"),
              })}
            </p>
          )}
        </section>
      </div>

      <div className="actions" role="toolbar">
        {entry.can.draft_uz && (
          <button type="button" className="primary" disabled={!canSave} onClick={save}>
            {busy ? t("common.saving") : t("kb.actions.saveDraft")}
          </button>
        )}
        {entry.can.approve_uz && (
          <button
            type="button"
            disabled={!canApproveUz}
            title={approveUzHint()}
            onClick={onApproveUz}
          >
            {t("kb.actions.approveUz")}
          </button>
        )}
        {entry.can.approve && (
          <button
            type="button"
            disabled={!canApproveRu}
            title={entry.approved ? t("kb.actions.alreadyApprovedRu") : undefined}
            onClick={onApproveRu}
          >
            {t("kb.actions.approveRu")}
          </button>
        )}
        {entry.can.clear_needs_review && (
          <button
            type="button"
            disabled={!canClear}
            title={entry.needs_review ? undefined : t("kb.actions.notFlagged")}
            onClick={onClearReview}
          >
            {t("kb.actions.clearReview")}
          </button>
        )}
        {!entry.can.approve && (
          <span className="muted small">{t("kb.actions.adminOnly")}: {t("kb.actions.approveUz")}, {t("kb.actions.approveRu")}, {t("kb.actions.clearReview")}</span>
        )}
      </div>
    </div>
  );
}
