// Small shared pieces: status badges, pager, error/loading lines, a select bound to a
// URL search param.
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { errorMessage } from "../api/client";

export function ErrorLine({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useTranslation();
  return (
    <p className="error" role="alert">
      {t("app.error", { message: errorMessage(error) })}
      {onRetry && (
        <>
          {" "}
          <button type="button" className="link" onClick={onRetry}>
            {t("app.retry")}
          </button>
        </>
      )}
    </p>
  );
}

export function Loading({ rows = 6 }: { rows?: number }) {
  const { t } = useTranslation();
  return (
    <div className="skeleton" role="status" aria-label={t("app.loading")}>
      {Array.from({ length: rows }, (_, i) => (
        <span key={i} />
      ))}
    </div>
  );
}

/** Empty table body: what was searched and how to get results, not a bare dash. */
export function EmptyRow({ colSpan, hint }: { colSpan: number; hint?: string }) {
  const { t } = useTranslation();
  return (
    <tr>
      <td colSpan={colSpan} className="empty">
        <strong>{t("common.nothingFound")}</strong>
        {hint ?? t("common.emptyHint")}
      </td>
    </tr>
  );
}

export type Tone = "neutral" | "warn" | "ok" | "info" | "danger";

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function uzTone(status: string): Tone {
  if (status === "approved") return "ok";
  if (status === "draft") return "info";
  return "neutral";
}

export function Pager({
  page,
  pageSize,
  total,
  onPage,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (page: number) => void;
}) {
  const { t } = useTranslation();
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="pager">
      <span className="muted">{t("common.total", { count: total })}</span>
      <button type="button" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        {t("common.prev")}
      </button>
      <span>{t("common.page", { page, pages })}</span>
      <button type="button" disabled={page >= pages} onClick={() => onPage(page + 1)}>
        {t("common.next")}
      </button>
    </div>
  );
}

export interface Option {
  value: string;
  label: string;
}

export function FilterSelect({
  id,
  label,
  value,
  options,
  onChange,
  allLabel,
}: {
  id: string;
  label: string;
  value: string;
  options: Option[];
  onChange: (value: string) => void;
  allLabel?: string;
}) {
  const { t } = useTranslation();
  return (
    <label className="filter" htmlFor={id}>
      <span>{label}</span>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">{allLabel ?? t("common.all")}</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}
