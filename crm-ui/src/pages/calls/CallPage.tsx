import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { fetchCall, recordingUrl } from "../../api/calls";
import { Badge, ErrorLine, Loading } from "../../components/common";
import { formatDateTime, formatDuration } from "../../lib/format";
import { Transcript } from "./Transcript";

function intakeValue(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function CallPage() {
  const { t } = useTranslation();
  const params = useParams();
  const id = Number(params.id);
  const call = useQuery({
    queryKey: ["calls", "detail", id],
    queryFn: () => fetchCall(id),
    enabled: Number.isInteger(id),
  });

  if (call.isPending) return <Loading />;
  if (call.isError) return <ErrorLine error={call.error} onRetry={() => call.refetch()} />;
  const c = call.data;
  const intake = Object.entries(c.intake_json);
  // `wide` facts take both columns of the phone grid (responsive.css)
  const facts: { label: string; value: string; wide?: boolean }[] = [
    { label: t("calls.header.started"), value: formatDateTime(c.started_at) },
    { label: t("calls.header.ended"), value: formatDateTime(c.ended_at) || t("common.dash") },
    { label: t("calls.header.duration"), value: formatDuration(c.duration_s) || t("common.dash") },
    { label: t("calls.header.direction"), value: t(`enums.direction.${c.direction}`) },
    { label: t("calls.header.from"), value: c.from_number },
    { label: t("calls.header.to"), value: c.to_number },
    { label: t("calls.header.lang"), value: t(`enums.language.${c.language_detected}`) },
    { label: t("calls.header.finalState"), value: t(`enums.state.${c.final_state}`) },
    {
      label: t("calls.header.lead"),
      // a lead from a call may have no name yet: show the phone alone, not "· phone"
      value: c.lead ? [c.lead.name, c.lead.phone].filter(Boolean).join(" · ") : t("common.dash"),
      wide: true,
    },
  ];

  return (
    <section className="call-page">
      <div className="page-head">
        <div>
          <Link to="/calls" className="back">
            ← {t("common.backToList")}
          </Link>
          <h1 data-testid="call-title">
            {t("calls.callTitle", { id: c.id })}{" "}
            <Badge tone={c.outcome.startsWith("escalate") ? "warn" : "info"}>
              {t(`enums.outcome.${c.outcome}`)}
            </Badge>
            {c.needs_review && <Badge tone="warn">{t("calls.header.needsReview")}</Badge>}
          </h1>
        </div>
      </div>

      <dl className="facts">
        {facts.map((fact) => (
          <div className={fact.wide ? "fact fact-wide" : "fact"} key={fact.label}>
            <dt>{fact.label}</dt>
            <dd>{fact.value}</dd>
          </div>
        ))}
      </dl>

      <section className="panel">
        <h2>{t("calls.recording")}</h2>
        {c.has_recording ? (
          <audio controls preload="metadata" src={recordingUrl(c.id)} data-testid="recording" />
        ) : (
          <p className="muted">{t("calls.noRecording")}</p>
        )}
      </section>

      <div className="two-col">
        <section className="panel">
          <h2>{t("calls.intake")}</h2>
          {intake.length === 0 ? (
            <p className="muted">{t("calls.intakeEmpty")}</p>
          ) : (
            <dl className="kv" data-testid="intake">
              {intake.map(([key, value]) => (
                <div key={key}>
                  <dt>{key}</dt>
                  <dd>{intakeValue(value)}</dd>
                </div>
              ))}
            </dl>
          )}
        </section>

        <section className="panel">
          <h2>{t("calls.escalations")}</h2>
          {c.escalations.length === 0 ? (
            <p className="muted">{t("common.dash")}</p>
          ) : (
            <ul className="escalations" data-testid="escalations">
              {c.escalations.map((e) => (
                <li key={e.id}>
                  <Badge tone={e.resolved ? "neutral" : "warn"}>
                    {e.resolved ? t("calls.escalation.resolved") : t("calls.escalation.open")}
                  </Badge>{" "}
                  <b>{t(`enums.escalationReason.${e.reason}`)}</b> · {t("calls.escalation.callback")}:{" "}
                  <span className="mono">{e.callback_phone}</span>
                  {e.notes && <div className="small">{e.notes}</div>}
                  <div className="muted small">
                    {formatDateTime(e.created_at)} · {t("calls.escalation.assigned")}:{" "}
                    {e.assigned_to ?? t("calls.escalation.unassigned")}
                    {e.resolved_at && ` · ${t("calls.escalation.resolvedAt", { at: formatDateTime(e.resolved_at) })}`}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="panel">
        <h2>{t("calls.transcript")}</h2>
        <Transcript turns={c.turns} />
      </section>
    </section>
  );
}
