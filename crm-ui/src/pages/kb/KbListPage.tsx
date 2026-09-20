import { useState } from "react";
import type { FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { fetchKbEntries, fetchKbMeta } from "../../api/kb";
import { KB_FILTER_KEYS } from "../../api/types";
import { Badge, ErrorLine, FilterSelect, Loading, Pager, uzTone } from "../../components/common";
import { useUrlFilters } from "../../lib/searchParams";

const PAGE_SIZE = 50;

export function KbListPage() {
  const { t } = useTranslation();
  const { filters, page, setFilter, setPage, reset, filterQuery } = useUrlFilters(KB_FILTER_KEYS);
  const [search, setSearch] = useState(filters.q ?? "");

  const meta = useQuery({ queryKey: ["kb", "meta"], queryFn: fetchKbMeta });
  const entries = useQuery({
    queryKey: ["kb", "entries", filters, page],
    queryFn: () => fetchKbEntries(filters, page, PAGE_SIZE),
    placeholderData: (previous) => previous,
  });

  function onSearch(event: FormEvent) {
    event.preventDefault();
    setFilter("q", search.trim());
  }

  const yesNo = (yes: string, no: string) => [
    { value: "true", label: yes },
    { value: "false", label: no },
  ];

  return (
    <section>
      <div className="page-head">
        <h1>{t("kb.listTitle")}</h1>
        {meta.data && (
          <div className="counts" data-testid="kb-counts">
            <span>
              <b>{meta.data.counts.total}</b> {t("kb.counts.total")}
            </span>
            <span>
              <b>{meta.data.counts.needs_review}</b> {t("kb.counts.needsReview")}
            </span>
            <span>
              <b>{meta.data.counts.approved}</b> {t("kb.counts.approved")}
            </span>
            <span>
              <b>{meta.data.counts.uz_draft}</b> {t("kb.counts.uzDraft")}
            </span>
            <span>
              <b>{meta.data.counts.uz_approved}</b> {t("kb.counts.uzApproved")}
            </span>
          </div>
        )}
      </div>

      <form className="filters" onSubmit={onSearch}>
        <FilterSelect
          id="f-section"
          label={t("kb.filters.section")}
          value={filters.section ?? ""}
          options={(meta.data?.sections ?? []).map((s) => ({
            value: s.name,
            label: `${s.name} (${s.count})`,
          }))}
          onChange={(v) => setFilter("section", v)}
        />
        <FilterSelect
          id="f-tier"
          label={t("kb.filters.riskTier")}
          value={filters.risk_tier ?? ""}
          options={(meta.data?.risk_tiers ?? [1, 2, 3]).map((tier) => ({
            value: String(tier),
            label: t(`enums.riskTier.${tier}`),
          }))}
          onChange={(v) => setFilter("risk_tier", v)}
        />
        <FilterSelect
          id="f-review"
          label={t("kb.filters.needsReview")}
          value={filters.needs_review ?? ""}
          options={yesNo(t("kb.filters.needsReviewYes"), t("kb.filters.needsReviewNo"))}
          onChange={(v) => setFilter("needs_review", v)}
        />
        <FilterSelect
          id="f-approved"
          label={t("kb.filters.approved")}
          value={filters.approved ?? ""}
          options={yesNo(t("kb.filters.approvedYes"), t("kb.filters.approvedNo"))}
          onChange={(v) => setFilter("approved", v)}
        />
        <FilterSelect
          id="f-uz"
          label={t("kb.filters.uzStatus")}
          value={filters.uz_status ?? ""}
          options={(meta.data?.uz_status ?? ["missing", "draft", "approved"]).map((s) => ({
            value: s,
            label: t(`enums.uzStatus.${s}`),
          }))}
          onChange={(v) => setFilter("uz_status", v)}
        />
        <FilterSelect
          id="f-active"
          label={t("kb.filters.active")}
          value={filters.active ?? ""}
          options={yesNo(t("kb.filters.activeYes"), t("kb.filters.activeNo"))}
          onChange={(v) => setFilter("active", v)}
        />
        <label className="filter grow" htmlFor="f-q">
          <span>{t("common.search")}</span>
          <input
            id="f-q"
            type="search"
            value={search}
            placeholder={t("common.searchKbPlaceholder")}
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

      {entries.isError && <ErrorLine error={entries.error} onRetry={() => entries.refetch()} />}
      {entries.isPending && <Loading />}
      {entries.data && (
        <>
          <table className="table kb-table" data-testid="kb-table">
            <thead>
              <tr>
                <th className="num">{t("kb.columns.number")}</th>
                <th>{t("kb.columns.section")}</th>
                <th>{t("kb.columns.question")}</th>
                <th>{t("kb.columns.riskTier")}</th>
                <th>{t("kb.columns.needsReview")}</th>
                <th>{t("kb.columns.approved")}</th>
                <th>{t("kb.columns.uzStatus")}</th>
              </tr>
            </thead>
            <tbody>
              {entries.data.items.length === 0 && (
                <tr>
                  <td colSpan={7} className="muted">
                    {t("common.nothingFound")}
                  </td>
                </tr>
              )}
              {entries.data.items.map((e) => (
                <tr key={e.number} className={e.active ? "" : "inactive"} data-number={e.number}>
                  <td className="num">
                    <Link to={`/kb/${e.number}${filterQuery}`}>Q{e.number}</Link>
                  </td>
                  <td className="section">{e.section}</td>
                  <td className="text">
                    <Link to={`/kb/${e.number}${filterQuery}`}>{e.question_ru}</Link>
                  </td>
                  <td className="num">{e.risk_tier}</td>
                  <td>{e.needs_review && <Badge tone="warn">{t("kb.badges.needsReview")}</Badge>}</td>
                  <td>
                    {e.approved ? (
                      <Badge tone="ok">{t("kb.filters.approvedYes")}</Badge>
                    ) : (
                      <span className="muted">{t("common.dash")}</span>
                    )}
                  </td>
                  <td>
                    <Badge tone={uzTone(e.uz_status)}>{t(`enums.uzStatus.${e.uz_status}`)}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pager page={page} pageSize={PAGE_SIZE} total={entries.data.total} onPage={setPage} />
        </>
      )}
    </section>
  );
}
