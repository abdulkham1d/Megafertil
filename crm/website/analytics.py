"""Funnel analytics behind the admin report (TZ §13): the period the owner picks (a
preset or a ?from=&to= range), the counters for that period, the metrics (conversion,
average cheque, repeat purchases, top pages, landing pages, exit pages) and the latest
test sessions and visits.

Pure reads: a period goes in, plain dicts come out. Nothing here renders HTML or knows
the admin. Absences (test finished but no phone, result but no order, the page a visit
ended on) are derived from the rows, never reported by the browser. Everything is
computed in our own database (rule 12); the metric definitions are in docs/DECISIONS.md
(B4-1).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import (
    Avg,
    BigIntegerField,
    Count,
    Exists,
    IntegerField,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    Sum,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from leads.models import Lead, LeadSource, LeadStatus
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
RANGE = "range"  # the key of a ?from=&to= period
RECENT_LIMIT = 20
TOP_LIMIT = 15

# ?from=&to= take exactly what <input type="date"> sends; outside these years a date is
# taken for a typo (and year 1 in Tashkent is not representable in UTC)
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_YEARS = (2000, 2100)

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


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=_tz())


def _today(now: datetime | None) -> date:
    return (now or timezone.now()).astimezone(_tz()).date()


def parse_period(value: str | None, now: datetime | None = None) -> Period:
    """today | 7d | 30d | all, in whole days of the project's time zone with today
    included. Anything else falls back to the default (30d)."""
    key = value if value in PERIODS else DEFAULT_PERIOD
    if key == "all":
        return Period(key, None, None)
    today = _today(now)
    start = today - timedelta(days=_PERIOD_DAYS[key] - 1)
    return Period(key, _midnight(start), _midnight(today + timedelta(days=1)))


def _parse_day(value: str) -> date:
    """YYYY-MM-DD between the years in _YEARS; anything else raises ValueError."""
    if not _DAY.fullmatch(value):
        raise ValueError(f"not a YYYY-MM-DD date: {value!r}")
    day = date.fromisoformat(value)
    if not _YEARS[0] <= day.year <= _YEARS[1]:
        raise ValueError(f"year out of range: {value!r}")
    return day


def parse_range(first: str | None, last: str | None, now: datetime | None = None) -> Period:
    """?from=&to=: whole Tashkent days with both ends included. No `from` = from the
    start, no `to` = up to today; a reversed pair is swapped. Raises ValueError when a
    given value is not a date, or when neither is given."""
    first, last = (first or "").strip(), (last or "").strip()
    if not first and not last:
        raise ValueError("no dates")
    start = _parse_day(first) if first else None
    end = _parse_day(last) if last else _today(now)
    if start is not None and start > end:
        start, end = end, start
    return Period(RANGE, _midnight(start) if start else None, _midnight(end + timedelta(days=1)))


def choose_period(
    period: str | None,
    first: str | None = None,
    last: str | None = None,
    now: datetime | None = None,
) -> tuple[Period, bool]:
    """The report's period: the ?from=&to= range when one is given and valid, else the
    ?period preset (default 30 days). The flag is True when a given range was rejected,
    so the page can say it fell back."""
    if not (first or "").strip() and not (last or "").strip():
        return parse_period(period, now), False
    try:
        return parse_range(first, last, now), False
    except ValueError:
        return parse_period(period, now), True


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


def _percent(part: int, whole: int) -> float | None:
    """part of whole in per cent, one decimal; None when there is nothing to divide by."""
    return round(100 * part / whole, 1) if whole else None


def _orders(date_from: datetime | None, date_to: datetime | None) -> QuerySet:
    """The orders the metrics count: created in the period and not cancelled."""
    return _within(
        Order.objects.exclude(status=OrderStatus.CANCELLED), "created_at", date_from, date_to
    )


def conversion(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    counts: dict | None = None,
) -> dict:
    """Step rates for the period, each over the rows of the same period: tests finished
    of started, tests with contact of finished, website leads (source landing, by
    created_at) of visits, orders of visits. `counts` is funnel_counts for the same
    period when the caller already has it."""
    counts = counts if counts is not None else funnel_counts(date_from, date_to)
    leads = _within(
        Lead.objects.filter(source=LeadSource.LANDING), "created_at", date_from, date_to
    ).count()
    visits, started, finished = (
        counts["visits"],
        counts["tests_started"],
        counts["tests_finished"],
    )
    return {
        "visits": visits,
        "tests_started": started,
        "tests_finished": finished,
        "tests_with_contact": counts["tests_with_contact"],
        "leads": leads,
        "orders": counts["orders"],
        "test_completion": _percent(finished, started),
        "contact_rate": _percent(counts["tests_with_contact"], finished),
        "lead_rate": _percent(leads, visits),
        "order_rate": _percent(counts["orders"], visits),
    }


def cheque(date_from: datetime | None = None, date_to: datetime | None = None) -> dict:
    """The average amount of the period's orders that carry one (whole sums; None when
    no order is priced yet) and how many orders that average is over."""
    row = (
        _orders(date_from, date_to)
        .filter(amount__isnull=False)
        .aggregate(avg=Avg("amount"), priced=Count("id"))
    )
    avg = row["avg"]
    if avg is not None:
        avg = Decimal(str(avg)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return {"avg": avg, "priced_orders": row["priced"]}


def avg_cheque(date_from: datetime | None = None, date_to: datetime | None = None):
    """Decimal | None: see `cheque`."""
    return cheque(date_from, date_to)["avg"]


def repeat_purchases(date_from: datetime | None = None, date_to: datetime | None = None) -> dict:
    """Buyers = leads with an order in the period. A repeat order is one of those orders
    that has an earlier order of the same lead, whenever that was (created_at, then id on
    a tie); cancelled orders count on neither side. A repeat buyer has a repeat order in
    the period; over all time that is a lead with two or more orders."""
    earlier = Order.objects.exclude(status=OrderStatus.CANCELLED).filter(
        Q(created_at__lt=OuterRef("created_at"))
        | Q(created_at=OuterRef("created_at"), pk__lt=OuterRef("pk")),
        lead=OuterRef("lead"),
    )
    row = (
        _orders(date_from, date_to)
        .annotate(repeat=Exists(earlier))
        .aggregate(
            buyers=Count("lead", distinct=True),
            repeat_buyers=Count("lead", distinct=True, filter=Q(repeat=True)),
            repeat_orders=Count("id", filter=Q(repeat=True)),
        )
    )
    return {**row, "repeat_rate": _percent(row["repeat_buyers"], row["buyers"])}


def top_pages(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = TOP_LIMIT,
) -> list[dict]:
    """Page views in the period by path, most viewed first, with the visits behind them."""
    return list(
        _within(FunnelEvent.objects.filter(event=EventName.PAGE_VIEW), "ts", date_from, date_to)
        .values("path")
        .annotate(views=Count("id"), visits=Count("visit", distinct=True))
        .order_by("-views", "path")[:limit]
    )


def _visit_left_a_lead() -> Q:
    """A visit left a lead when one of its tests has one, a lead carries its session id
    (the two ways `services.lead_for_visit` resolves it), or an order was placed on it."""
    return (
        Q(Exists(TestSubmission.objects.filter(visit=OuterRef("pk"), lead__isnull=False)))
        | Q(Exists(Lead.objects.filter(session_id=OuterRef("session_id")).exclude(session_id="")))
        | Q(Exists(Order.objects.filter(visit=OuterRef("pk"))))
    )


def landing_effectiveness(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = TOP_LIMIT,
) -> list[dict]:
    """Visits first seen in the period by their landing page, busiest first: how many
    left a lead, how many orders they placed (not cancelled) and how many visits placed
    one. Both rates are shares of the visits (a visit with two orders counts once), so
    they stay within 100 %."""
    rows = (
        _within(Visit.objects.all(), "first_seen", date_from, date_to)
        .annotate(orders_n=_count_per_visit(Order.objects.exclude(status=OrderStatus.CANCELLED)))
        .values("landing_path")
        .annotate(
            visits=Count("id"),
            leads=Count("id", filter=_visit_left_a_lead()),
            orders=Coalesce(Sum("orders_n"), 0),
            ordered=Count("id", filter=Q(orders_n__gt=0)),
        )
        .order_by("-visits", "landing_path")[:limit]
    )
    return [
        {
            **row,
            "lead_rate": _percent(row["leads"], row["visits"]),
            "order_rate": _percent(row["ordered"], row["visits"]),
        }
        for row in rows
    ]


def exit_pages(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = TOP_LIMIT,
) -> list[dict]:
    """Where visits without an order ended: the path of each such visit's last page view
    (by ts, then id), for visits first seen in the period, most frequent first. `share`
    is over all those exits, not only the rows shown."""
    last_view = (
        FunnelEvent.objects.filter(visit=OuterRef("pk"), event=EventName.PAGE_VIEW)
        .order_by("-ts", "-pk")
        .values("path")[:1]
    )
    exits = (
        _within(Visit.objects.all(), "first_seen", date_from, date_to)
        .filter(~Exists(Order.objects.filter(visit=OuterRef("pk"))))
        .annotate(exit_path=Subquery(last_view))
        .filter(exit_path__isnull=False)
    )
    total = exits.count()
    rows = (
        exits.values("exit_path")
        .annotate(exits=Count("id"))
        .order_by("-exits", "exit_path")[:limit]
    )
    return [
        {"path": row["exit_path"], "exits": row["exits"], "share": _percent(row["exits"], total)}
        for row in rows
    ]


def report(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    lang: str | None = "ru",
) -> dict:
    """Everything the funnel page shows for one period, in a fixed number of queries."""
    counts = funnel_counts(date_from, date_to)
    span = (date_from, date_to)
    return {
        "funnel": counts,
        "conversion": conversion(*span, counts=counts),
        "cheque": cheque(*span),
        "repeat": repeat_purchases(*span),
        "top_pages": top_pages(*span),
        "landings": landing_effectiveness(*span),
        "exits": exit_pages(*span),
        "recent_tests": recent_tests(*span, lang=lang),
        "recent_visits": recent_visits(*span),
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
