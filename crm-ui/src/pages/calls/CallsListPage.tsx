import { useState } from "react";
import type { FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { fetchCalls } from "../../api/calls";
import { CALL_FILTER_KEYS, OUTCOMES } from "../../api/types";
import type { CallListItem } from "../../api/types";
import { Badge, ErrorLine, FilterSelect, EmptyRow, Loading, Pager } from "../../components/common";
import { formatDateTime, formatDuration } from "../../lib/format";
import { PHONE, useMediaQuery } from "../../lib/media";
import { useUrlFilters } from "../../lib/searchParams";
import { CallCards } from "./CallCards";

const PAGE_SIZE = 50;

export function CallsListPage() {
  const { t } = useTranslation();
  const { filters, page, setFilter, setPage, reset } = useUrlFilters(CALL_FILTER_KEYS);
  const [search, setSearch] = useState(filters.q ?? "");
  const phone = useMediaQuery(PHONE);

  const calls = useQuery({
    queryKey: ["calls", filters, page],
    queryFn: () => fetchCalls(filters, page, PAGE_SIZE),
    placeholderData: (previous) => previous,
  });

  function onSearch(event: FormEvent) {
    event.preventDefault();
    setFilter("q", search.trim());
  }

  return (
    <section>
      <div className="page-head">
        <h1>{t("calls.listTitle")}</h1>
      </div>

      <form className="filters" onSubmit={onSearch}>
        <label className="filter" htmlFor="f-from">
          <span>{t("calls.filters.dateFrom")}</span>
          <input
            id="f-from"
            type="date"
            value={filters.date_from ?? ""}
            onChange={(e) => setFilter("date_from", e.target.value)}
          />
        </label>
        <label className="filter" htmlFor="f-to">
          <span>{t("calls.filters.dateTo")}</span>
          <input
            id="f-to"
            type="date"
            value={filters.date_to ?? ""}
            onChange={(e) => setFilter("date_to", e.target.value)}
          />
        </label>
        <FilterSelect
          id="f-lang"
          label={t("calls.filters.lang")}
          value={filters.lang ?? ""}
          options={[
            { value: "ru", label: t("enums.language.ru") },
            { value: "uz", label: t("enums.language.uz") },
          ]}
          onChange={(v) => setFilter("lang", v)}
        />
        <FilterSelect
          id="f-outcome"
          label={t("calls.filters.outcome")}
          value={filters.outcome ?? ""}
          options={OUTCOMES.map((o) => ({ value: o, label: t(`enums.outcome.${o}`) }))}
          onChange={(v) => setFilter("outcome", v)}
        />
        <FilterSelect
          id="f-esc"
          label={t("calls.filters.hasEscalation")}
          value={filters.has_escalation ?? ""}
          options={[
            { value: "true", label: t("calls.filters.hasEscalationYes") },
            { value: "false", label: t("calls.filters.hasEscalationNo") },
          ]}
          onChange={(v) => setFilter("has_escalation", v)}
        />
        <FilterSelect
          id="f-rec"
          label={t("calls.filters.hasRecording")}
          value={filters.has_recording ?? ""}
          options={[
            { value: "true", label: t("calls.filters.hasRecordingYes") },
            { value: "false", label: t("calls.filters.hasRecordingNo") },
          ]}
          onChange={(v) => setFilter("has_recording", v)}
        />
        <label className="filter grow" htmlFor="f-q">
          <span>{t("common.search")}</span>
          <input
            id="f-q"
            type="search"
            value={search}
            placeholder={t("common.searchCallsPlaceholder")}
            onChange={(e) => setSearch(e.target.value)}
          />
        </label>
        <button type="submit">{t("common.apply")}</button>
        <button
          type="button"
          className="link"
          onClick={() => {
            setSearch("");
            reset();
          }}
        >
          {t("common.reset")}
        </button>
      </form>

      {calls.isError && <ErrorLine error={calls.error} onRetry={() => calls.refetch()} />}
      {calls.isPending && <Loading />}
      {calls.data && (
        <>
          {phone ? <CallCards calls={calls.data.items} /> : <CallsTable calls={calls.data.items} />}
          <Pager page={page} pageSize={PAGE_SIZE} total={calls.data.total} onPage={setPage} />
        </>
      )}
    </section>
  );
}

/** The desktop list: one row per call. */
function CallsTable({ calls }: { calls: CallListItem[] }) {
  const { t } = useTranslation();
  return (
    <div className="table-scroll">
      <table className="table calls-table" data-testid="calls-table">
        <thead>
          <tr>
            <th className="num">{t("calls.columns.id")}</th>
            <th>{t("calls.columns.started")}</th>
            <th>{t("calls.columns.caller")}</th>
            <th>{t("calls.columns.direction")}</th>
            <th>{t("calls.columns.lang")}</th>
            <th>{t("calls.columns.outcome")}</th>
            <th className="num">{t("calls.columns.duration")}</th>
            <th className="num">{t("calls.columns.turns")}</th>
            <th>{t("calls.columns.recording")}</th>
            <th>{t("calls.columns.escalation")}</th>
            <th>{t("calls.columns.lead")}</th>
          </tr>
        </thead>
        <tbody>
          {calls.length === 0 && <EmptyRow colSpan={11} />}
          {calls.map((c) => (
            <tr key={c.id} data-call-id={c.id}>
              <td className="num">
                <Link to={`/calls/${c.id}`}>#{c.id}</Link>
              </td>
              <td>
                <Link to={`/calls/${c.id}`}>{formatDateTime(c.started_at)}</Link>
              </td>
              <td className="mono">{c.caller_number}</td>
              <td>{t(`enums.direction.${c.direction}`)}</td>
              <td>{t(`enums.language.${c.language_detected}`)}</td>
              <td>{t(`enums.outcome.${c.outcome}`)}</td>
              <td className="num">{formatDuration(c.duration_s)}</td>
              <td className="num">{c.turns_count}</td>
              <td>{c.has_recording ? <Badge tone="ok">●</Badge> : <span className="muted">{t("common.dash")}</span>}</td>
              <td>
                {c.has_escalation ? (
                  <Badge tone={c.open_escalations > 0 ? "warn" : "neutral"}>
                    {c.open_escalations > 0 ? t("calls.escalation.open") : t("calls.escalation.resolved")}
                  </Badge>
                ) : (
                  <span className="muted">{t("common.dash")}</span>
                )}
              </td>
              <td>{c.lead_name ?? <span className="muted">{t("common.dash")}</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
