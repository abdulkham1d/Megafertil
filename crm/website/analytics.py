"""Funnel analytics behind the admin report (TZ §13): the period the owner picks, the
counters for that period, and the latest test sessions and visits.

Pure reads: a period goes in, plain dicts come out. Nothing here renders HTML or knows
the admin, so the full analytics (plans/megafertil-finish.md, B4-1) extends this module
without touching the page. Absences (test finished but no phone, result but no order)
are derived from the rows, never reported by the browser.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import BigIntegerField, Count, IntegerField, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone

from leads.models import Lead, LeadStatus
from website.models import (
    EventName,
    FunnelEvent,
    Order,
    OrderStatus,
    TestDefinition,
    TestSubmission,
    Visit,
)
from website.testing import DEFINITION_PATH, DefinitionError, parse_definition

PERIODS = ("today", "7d", "30d", "all")
DEFAULT_PERIOD = "30d"
_PERIOD_DAYS = {"today": 1, "7d": 7, "30d": 30}
RECENT_LIMIT = 20

# contact state of a test session (recent_tests)
CONTACT_LEAD = "lead"
CONTACT_DECLINED = "declined"
CONTACT_NO_PHONE = "no_phone"
CONTACT_NOT_FINISHED = "not_finished"

# how far a visit got in the test (recent_visits)
TEST_NONE = "none"
TEST_STARTED = "started"
TEST_FINISHED = "finished"

_PAID = (OrderStatus.PAID, OrderStatus.DELIVERED)


def _tz() -> ZoneInfo:
    return ZoneInfo(settings.TIME_ZONE)


@dataclass(frozen=True)
class Period:
    """`date_from` inclusive, `date_to` exclusive, both aware; None means unbounded."""

    key: str
    date_from: datetime | None
    date_to: datetime | None

    @property
    def first_day(self) -> date | None:
        return self.date_from.astimezone(_tz()).date() if self.date_from else None

    @property
    def last_day(self) -> date | None:
        if self.date_to is None:
            return None
        return self.date_to.astimezone(_tz()).date() - timedelta(days=1)


def parse_period(value: str | None, now: datetime | None = None) -> Period:
    """today | 7d | 30d | all, in whole days of the project's time zone with today
    included. Anything else falls back to the default (30d)."""
    key = value if value in PERIODS else DEFAULT_PERIOD
    if key == "all":
        return Period(key, None, None)
    tz = _tz()
    today = (now or timezone.now()).astimezone(tz).date()
    start = today - timedelta(days=_PERIOD_DAYS[key] - 1)
    return Period(
        key,
        datetime.combine(start, time.min, tzinfo=tz),
        datetime.combine(today + timedelta(days=1), time.min, tzinfo=tz),
    )


def _within(qs: QuerySet, field: str, date_from: datetime | None, date_to: datetime | None):
    if date_from is not None:
        qs = qs.filter(**{f"{field}__gte": date_from})
    if date_to is not None:
        qs = qs.filter(**{f"{field}__lt": date_to})
    return qs


def funnel_counts(date_from: datetime | None = None, date_to: datetime | None = None) -> dict:
    """The report's counters for the period: visits by first_seen, events by ts, test
    sessions by started_at, orders and leads by created_at. No bounds = all time."""
    events = dict(
        _within(FunnelEvent.objects.all(), "ts", date_from, date_to)
        .order_by()
        .values_list("event")
        .annotate(n=Count("id"))
    )
    finished = Q(finished_at__isnull=False)
    tests = _within(TestSubmission.objects.all(), "started_at", date_from, date_to).aggregate(
        started=Count("id"),
        finished=Count("id", filter=finished),
        no_phone=Count("id", filter=finished & Q(lead__isnull=True)),
        with_contact=Count("id", filter=finished & Q(lead__isnull=False)),
    )
    orders = _within(
        Order.objects.exclude(status=OrderStatus.CANCELLED), "created_at", date_from, date_to
    ).aggregate(total=Count("id"), paid=Count("id", filter=Q(status__in=_PAID)))
    leads = dict(
        _within(Lead.objects.all(), "created_at", date_from, date_to)
        .order_by()
        .values_list("status")
        .annotate(n=Count("id"))
    )
    visits = _within(Visit.objects.all(), "first_seen", date_from, date_to)
    return {
        "visits": visits.count(),
        "page_views": events.get(EventName.PAGE_VIEW, 0),
        "viewed_product": events.get(EventName.VIEWED_PRODUCT, 0),
        "tests_started": tests["started"],
        "tests_finished": tests["finished"],
        "tests_finished_no_phone": tests["no_phone"],
        "tests_with_contact": tests["with_contact"],
        "checkout_started": events.get(EventName.CHECKOUT_STARTED, 0),
        "checkout_abandoned": events.get(EventName.CHECKOUT_ABANDONED, 0),
        "orders": orders["total"],
        "orders_paid": orders["paid"],
        "callbacks": events.get(EventName.CALLBACK_REQUESTED, 0),
        "leads_by_status": [(label, leads.get(value, 0)) for value, label in LeadStatus.choices],
        "by_source": list(
            visits.exclude(utm_source="")
            .values("utm_source")
            .annotate(n=Count("id"))
            .order_by("-n", "utm_source")[:15]
        ),
    }


def result_labels(lang: str | None = "ru") -> dict[str, str]:
    """result_key -> the result title the visitor saw, from the stored test definition
    (the repo file while none is stored). Unparsable -> {} and the key is shown."""
    row = TestDefinition.current()
    text = row.yaml_text if row is not None else DEFINITION_PATH.read_text(encoding="utf-8")
    try:
        definition = parse_definition(text)
    except DefinitionError:
        return {}
    field = "uz" if (lang or "").startswith("uz") else "ru"
    return {spec.key: getattr(spec.title, field) for spec in definition.results.values()}


def _lead_dict(lead: Lead | None) -> dict | None:
    if lead is None:
        return None
    return {"id": lead.pk, "name": lead.name, "phone": lead.phone}


def _contact_state(submission: TestSubmission) -> str:
    if submission.lead_id is not None:
        return CONTACT_LEAD
    if submission.wants_contact is False:
        return CONTACT_DECLINED
    if submission.finished_at is None:
        return CONTACT_NOT_FINISHED
    return CONTACT_NO_PHONE


def recent_tests(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = RECENT_LIMIT,
    lang: str | None = "ru",
) -> list[dict]:
    """The latest test sessions started in the period, newest first, with the contact
    state and the visit's utm. Two queries whatever the limit."""
    submissions = (
        _within(TestSubmission.objects.all(), "started_at", date_from, date_to)
        .select_related("lead", "visit")
        .defer("answers", "facts", "lifestyle", "kb_numbers")
        .order_by("-started_at")[:limit]
    )
    labels = result_labels(lang)
    return [
        {
            "id": str(s.pk),
            "started_at": s.started_at,
            "finished_at": s.finished_at,
            "finished": s.finished_at is not None,
            "lang": s.lang,
            "verdict": s.verdict,
            "result_key": s.result_key,
            "result_label": labels.get(s.result_key, s.result_key),
            "contact": _contact_state(s),
            "lead": _lead_dict(s.lead),
            "visit_id": s.visit_id,
            "utm_source": s.visit.utm_source if s.visit else "",
            "utm_campaign": s.visit.utm_campaign if s.visit else "",
        }
        for s in submissions
    ]


def _count_per_visit(qs: QuerySet) -> Coalesce:
    """A correlated COUNT per visit row, so several counts on one row never multiply
    each other the way JOIN + COUNT would."""
    per_visit = qs.filter(visit=OuterRef("pk")).order_by().values("visit").annotate(n=Count("pk"))
    return Coalesce(Subquery(per_visit.values("n")[:1], output_field=IntegerField()), 0)


def _lead_of_visit() -> Coalesce:
    """`services.lead_for_visit` as one SQL expression: the lead of the visit's latest
    test that has one, else the latest lead created with the visit's session id."""
    by_test = (
        TestSubmission.objects.filter(visit=OuterRef("pk"), lead__isnull=False)
        .order_by("-started_at")
        .values("lead_id")[:1]
    )
    by_session = (
        Lead.objects.filter(session_id=OuterRef("session_id"))
        .exclude(session_id="")
        .order_by("-created_at")
        .values("id")[:1]
    )
    return Coalesce(Subquery(by_test), Subquery(by_session), output_field=BigIntegerField())


def _test_state(started: int, finished: int) -> str:
    if finished:
        return TEST_FINISHED
    return TEST_STARTED if started else TEST_NONE


def recent_visits(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = RECENT_LIMIT,
) -> list[dict]:
    """The latest visits first seen in the period, newest first: utm, landing page,
    page views, how far the test got, the lead and the orders. Two queries."""
    visits = list(
        _within(Visit.objects.all(), "first_seen", date_from, date_to)
        .annotate(
            page_views=_count_per_visit(FunnelEvent.objects.filter(event=EventName.PAGE_VIEW)),
            tests_started=_count_per_visit(TestSubmission.objects.all()),
            tests_finished=_count_per_visit(
                TestSubmission.objects.filter(finished_at__isnull=False)
            ),
            orders_count=_count_per_visit(Order.objects.exclude(status=OrderStatus.CANCELLED)),
            lead_ref=_lead_of_visit(),
        )
        .order_by("-first_seen")[:limit]
    )
    leads = Lead.objects.only("id", "name", "phone").in_bulk(
        {v.lead_ref for v in visits if v.lead_ref is not None}
    )
    return [
        {
            "id": v.pk,
            "session": v.session_id[:8],
            "first_seen": v.first_seen,
            "lang": v.lang,
            "utm_source": v.utm_source,
            "utm_campaign": v.utm_campaign,
            "landing_path": v.landing_path,
            "page_views": v.page_views,
            "test": _test_state(v.tests_started, v.tests_finished),
            "lead": _lead_dict(leads.get(v.lead_ref)),
            "orders": v.orders_count,
        }
        for v in visits
    ]
