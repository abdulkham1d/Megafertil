import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { errorMessage } from "../../api/client";
import {
  approveRu,
  approveUz,
  clearReview,
  fetchKbEntry,
  fetchKbNumbers,
  saveUzDraft,
} from "../../api/kb";
import { KB_FILTER_KEYS } from "../../api/types";
import type { KbEntry, UzDraft } from "../../api/types";
import { Badge, ErrorLine, Loading } from "../../components/common";
import { formatDateTime } from "../../lib/format";
import { useUrlFilters } from "../../lib/searchParams";
import { EntryEditor } from "./EntryEditor";

type ActionKey = "saveDraft" | "approveUz" | "approveRu" | "clearReview";

function isEditable(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
}

export function KbEntryPage() {
  const { t } = useTranslation();
  const params = useParams();
  const number = Number(params.number);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { filters, filterQuery } = useUrlFilters(KB_FILTER_KEYS);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const entry = useQuery({
    queryKey: ["kb", "entry", number],
    queryFn: () => fetchKbEntry(number),
    enabled: Number.isInteger(number),
  });
  const numbers = useQuery({
    queryKey: ["kb", "numbers", filters],
    queryFn: () => fetchKbNumbers(filters),
  });

  const list = numbers.data ?? [];
  const index = list.indexOf(number);
  const prev = index > 0 ? list[index - 1] : undefined;
  const next = index >= 0 && index < list.length - 1 ? list[index + 1] : undefined;

  function go(target: number | undefined) {
    if (target !== undefined) navigate(`/kb/${target}${filterQuery}`);
  }

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const editable = isEditable(event.target);
      if (event.altKey && event.key === "ArrowDown") {
        event.preventDefault();
        go(next);
      } else if (event.altKey && event.key === "ArrowUp") {
        event.preventDefault();
        go(prev);
      } else if (!editable && !event.ctrlKey && !event.altKey && event.key === "]") {
        go(next);
      } else if (!editable && !event.ctrlKey && !event.altKey && event.key === "[") {
        go(prev);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  function afterAction(key: ActionKey) {
    return (updated: KbEntry) => {
      queryClient.setQueryData(["kb", "entry", number], updated);
      void queryClient.invalidateQueries({ queryKey: ["kb", "entries"] });
      void queryClient.invalidateQueries({ queryKey: ["kb", "meta"] });
      void queryClient.invalidateQueries({ queryKey: ["kb", "numbers"] });
      setError(null);
      setNotice(t(`kb.done.${key}`));
    };
  }

  function onError(err: unknown) {
    setNotice(null);
    setError(t("kb.actionFailed", { message: errorMessage(err) }));
  }

  const save = useMutation({
    mutationFn: (draft: UzDraft) => saveUzDraft(number, draft),
    onSuccess: afterAction("saveDraft"),
    onError: (err) => {
      setNotice(null);
      setError(t("kb.saveFailed", { message: errorMessage(err) }));
    },
  });
  const doApproveUz = useMutation({
    mutationFn: () => approveUz(number),
    onSuccess: afterAction("approveUz"),
    onError,
  });
  const doApproveRu = useMutation({
    mutationFn: () => approveRu(number),
    onSuccess: afterAction("approveRu"),
    onError,
  });
  const doClear = useMutation({
    mutationFn: () => clearReview(number),
    onSuccess: afterAction("clearReview"),
    onError,
  });
  const busy = save.isPending || doApproveUz.isPending || doApproveRu.isPending || doClear.isPending;

  useEffect(() => {
    setNotice(null);
    setError(null);
  }, [number]);

  if (entry.isPending) return <Loading />;
  if (entry.isError) return <ErrorLine error={entry.error} onRetry={() => entry.refetch()} />;
  const e = entry.data;

  return (
    <section className="entry-page">
      <div className="page-head">
        <div>
          <Link to={`/kb${filterQuery}`} className="back">
            ← {t("common.backToList")}
          </Link>
          <h1 data-testid="entry-title">
            {t("kb.entryTitle", { number: e.number })}
            {!e.active && <Badge tone="danger">{t("kb.badges.inactive")}</Badge>}
            {e.needs_review && <Badge tone="warn">{t("kb.badges.needsReview")}</Badge>}
            <Badge tone="neutral">{t("kb.badges.tier", { tier: e.risk_tier })}</Badge>
          </h1>
          <p className="muted">{e.section}</p>
        </div>
        <div className="entry-nav">
          <span className="muted" data-testid="entry-position">
            {index >= 0
              ? t("kb.position", { index: index + 1, total: list.length })
              : numbers.data
                ? t("kb.positionOutside")
                : ""}
          </span>
          <button type="button" disabled={prev === undefined} onClick={() => go(prev)}>
            ← {t("common.prev")}
          </button>
          <button type="button" disabled={next === undefined} onClick={() => go(next)}>
            {t("common.next")} →
          </button>
        </div>
      </div>

      {notice && (
        <p className="notice" role="status" data-testid="notice">
          {notice}
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <EntryEditor
        key={e.number}
        entry={e}
        busy={busy}
        onSaveDraft={(draft) => save.mutate(draft)}
        onApproveUz={() => doApproveUz.mutate()}
        onApproveRu={() => doApproveRu.mutate()}
        onClearReview={() => doClear.mutate()}
      />

      <p className="muted small kbd-hint">{t("kb.shortcuts")}</p>

      <section className="history">
        <h2>{t("kb.history")}</h2>
        {e.approved_by && e.approved_at && (
          <p className="muted small">{t("kb.approvedBy", { user: e.approved_by, at: formatDateTime(e.approved_at) })}</p>
        )}
        {e.events.length === 0 ? (
          <p className="muted">{t("kb.historyEmpty")}</p>
        ) : (
          <ul className="events" data-testid="events">
            {e.events.map((ev, i) => (
              <li key={`${ev.at}-${i}`}>
                <span className="muted">{formatDateTime(ev.at)}</span> {ev.user ?? t("kb.historyImport")} —{" "}
                {t(`enums.reviewAction.${ev.action}`)}
              </li>
            ))}
          </ul>
        )}
      </section>
    </section>
  );
}
