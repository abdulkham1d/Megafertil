// The KB list on a phone: one card per entry instead of the 7-column table. The entry
// number is the link; it stretches over the whole card, and it carries the current
// filter so prev/next on the entry page walks the same list. Pure.
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import type { KbListItem } from "../../api/types";
import { Badge, uzTone } from "../../components/common";

export function KbCards({ entries, filterQuery }: { entries: KbListItem[]; filterQuery: string }) {
  const { t } = useTranslation();
  if (entries.length === 0) {
    return (
      <p className="cards-empty" data-testid="kb-cards">
        <strong>{t("common.nothingFound")}</strong>
        {t("common.emptyHint")}
      </p>
    );
  }
  return (
    <ul className="cards" data-testid="kb-cards">
      {entries.map((e) => (
        <li key={e.number} className={`card${e.active ? "" : " inactive"}`} data-number={e.number}>
          <div className="card-top">
            <Link to={`/kb/${e.number}${filterQuery}`} className="card-link">
              <b>Q{e.number}</b>
            </Link>
            <span className="muted small">{t("kb.badges.tier", { tier: e.risk_tier })}</span>
          </div>
          <p className="card-text">{e.question_ru}</p>
          <div className="card-badges">
            {!e.active && <Badge tone="danger">{t("kb.badges.inactive")}</Badge>}
            {e.needs_review && <Badge tone="warn">{t("kb.badges.needsReview")}</Badge>}
            <Badge tone={e.approved ? "ok" : "neutral"}>
              {e.approved ? t("kb.badges.approved") : t("kb.badges.notApproved")}
            </Badge>
            <Badge tone={uzTone(e.uz_status)}>
              {t("kb.card.uz", { status: t(`enums.uzStatus.${e.uz_status}`) })}
            </Badge>
          </div>
          <div className="card-line muted small">{e.section}</div>
        </li>
      ))}
    </ul>
  );
}
