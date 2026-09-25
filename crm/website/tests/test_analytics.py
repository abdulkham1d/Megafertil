"""Funnel analytics for the admin report: period parsing in Tashkent days, exact counts
inside a period, the recent test sessions and visits, and a bounded number of queries."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from leads.models import Lead, LeadStatus
from website import analytics
from website.analytics import (
    CONTACT_DECLINED,
    CONTACT_LEAD,
    CONTACT_NO_PHONE,
    CONTACT_NOT_FINISHED,
    TEST_FINISHED,
    TEST_NONE,
    TEST_STARTED,
    funnel_counts,
    parse_period,
    recent_tests,
    recent_visits,
)
from website.models import (
    EventName,
    FunnelEvent,
    Order,
    OrderStatus,
    Product,
    ProductVariant,
    TestDefinition,
    TestSubmission,
    Visit,
)
from website.services import lead_for_visit
from website.testing import DEFINITION_PATH, parse_definition

TASHKENT = ZoneInfo("Asia/Tashkent")
NOW = datetime(2026, 9, 24, 10, 0, tzinfo=TASHKENT)
INSIDE = NOW - timedelta(hours=1)
OUTSIDE = NOW - timedelta(days=40)


# --- fixture helpers: auto_now_add fields are set with update() after create ---------


def _visit(session: str, when: datetime, **fields) -> Visit:
    visit = Visit.objects.create(session_id=session, **fields)
    Visit.objects.filter(pk=visit.pk).update(first_seen=when)
    return visit


def _lead(phone: str, when: datetime, **fields) -> Lead:
    lead = Lead.objects.create(phone=phone, source="landing", language="uz", **fields)
    Lead.objects.filter(pk=lead.pk).update(created_at=when)
    return lead


def _test(when: datetime, *, finished: bool = True, lang: str = "uz", **fields) -> TestSubmission:
    submission = TestSubmission.objects.create(
        lang=lang, finished_at=when + timedelta(minutes=3) if finished else None, **fields
    )
    TestSubmission.objects.filter(pk=submission.pk).update(started_at=when)
    return submission


def _event(visit: Visit, event: str, when: datetime) -> None:
    FunnelEvent.objects.create(visit=visit, event=event, path="/", ts=when)


@pytest.fixture
def variant(db) -> ProductVariant:
    return ProductVariant.objects.create(
        product=Product.main(), sku="MF-180", title_uz="180", title_ru="180", capsules=180
    )


def _order(lead: Lead, variant: ProductVariant, when: datetime, status=OrderStatus.NEW, visit=None):
    order = Order.objects.create(
        lead=lead,
        visit=visit,
        variant=variant,
        name="A",
        phone=lead.phone,
        region="andijan",
        delivery_method="post",
        lang="uz",
        status=status,
    )
    Order.objects.filter(pk=order.pk).update(created_at=when)
    return order


# --- period ---------------------------------------------------------------------------


def test_periods_are_whole_tashkent_days_with_today_included():
    today = parse_period("today", now=NOW)
    assert today.key == "today"
    assert today.date_from == datetime(2026, 9, 24, tzinfo=TASHKENT)
    assert today.date_to == datetime(2026, 9, 25, tzinfo=TASHKENT)
    assert (today.first_day.isoformat(), today.last_day.isoformat()) == (
        "2026-09-24",
        "2026-09-24",
    )
    week = parse_period("7d", now=NOW)
    assert week.date_from == datetime(2026, 9, 18, tzinfo=TASHKENT)
    assert week.date_to == today.date_to
    month = parse_period("30d", now=NOW)
    assert month.date_from == datetime(2026, 8, 26, tzinfo=TASHKENT)
    assert month.first_day.isoformat() == "2026-08-26"
    everything = parse_period("all", now=NOW)
    assert (everything.date_from, everything.date_to) == (None, None)
    assert (everything.first_day, everything.last_day) == (None, None)


def test_today_follows_tashkent_not_utc():
    # 00:30 in Tashkent on the 24th is still the 23rd in UTC
    just_after_midnight = datetime(2026, 9, 23, 19, 30, tzinfo=ZoneInfo("UTC"))
    assert parse_period("today", now=just_after_midnight).first_day.isoformat() == "2026-09-24"
    late_evening = datetime(2026, 9, 24, 23, 30, tzinfo=TASHKENT)
    assert parse_period("today", now=late_evening).first_day.isoformat() == "2026-09-24"


@pytest.mark.parametrize("value", [None, "", "bogus", "ALL", "365d", "7"])
def test_an_unknown_period_falls_back_to_30_days(value):
    period = parse_period(value, now=NOW)
    assert period.key == analytics.DEFAULT_PERIOD == "30d"
    assert period.date_from == datetime(2026, 8, 26, tzinfo=TASHKENT)


# --- counters -------------------------------------------------------------------------


@pytest.fixture
def funnel_rows(db, variant):
    """Rows inside the last 7 days and rows 40 days old."""
    fresh = _visit("s-fresh", INSIDE, utm_source="instagram")
    old = _visit("s-old", OUTSIDE, utm_source="telegram")
    for event in (EventName.PAGE_VIEW, EventName.PAGE_VIEW, EventName.VIEWED_PRODUCT):
        _event(fresh, event, INSIDE)
    for event in (
        EventName.CHECKOUT_STARTED,
        EventName.CHECKOUT_ABANDONED,
        EventName.CALLBACK_REQUESTED,
    ):
        _event(fresh, event, INSIDE)
    _event(old, EventName.PAGE_VIEW, OUTSIDE)
    _event(old, EventName.CALLBACK_REQUESTED, OUTSIDE)
    lead_fresh = _lead("+998901111111", INSIDE, status=LeadStatus.TEST_DONE)
    lead_old = _lead("+998902222222", OUTSIDE)
    _test(INSIDE, visit=fresh, lead=lead_fresh)
    _test(INSIDE, visit=fresh)  # finished, no phone
    _test(INSIDE, visit=fresh, finished=False)
    _test(OUTSIDE, visit=old, lead=lead_old)
    _order(lead_fresh, variant, INSIDE)
    _order(lead_fresh, variant, INSIDE, OrderStatus.PAID)
    _order(lead_fresh, variant, INSIDE, OrderStatus.CANCELLED)
    _order(lead_old, variant, OUTSIDE, OrderStatus.DELIVERED)


def _by_status(counts: dict) -> dict[str, int]:
    labels = dict(LeadStatus.choices)
    return {value: dict(counts["leads_by_status"])[labels[value]] for value in labels}


def test_funnel_counts_are_exact_inside_the_period(funnel_rows):
    period = parse_period("7d", now=NOW)
    counts = funnel_counts(period.date_from, period.date_to)
    assert {k: v for k, v in counts.items() if k not in ("leads_by_status", "by_source")} == {
        "visits": 1,
        "page_views": 2,
        "viewed_product": 1,
        "tests_started": 3,
        "tests_finished": 2,
        "tests_finished_no_phone": 1,
        "tests_with_contact": 1,
        "checkout_started": 1,
        "checkout_abandoned": 1,
        "orders": 2,
        "orders_paid": 1,
        "callbacks": 1,
    }
    statuses = _by_status(counts)
    assert statuses[LeadStatus.TEST_DONE] == 1 and statuses[LeadStatus.NEW] == 0
    assert sum(statuses.values()) == 1
    assert counts["by_source"] == [{"utm_source": "instagram", "n": 1}]


def test_funnel_counts_without_bounds_cover_all_time(funnel_rows):
    counts = funnel_counts()
    assert counts["visits"] == 2 and counts["page_views"] == 3 and counts["callbacks"] == 2
    assert (counts["tests_started"], counts["tests_finished"], counts["tests_with_contact"]) == (
        4,
        3,
        2,
    )
    assert (counts["orders"], counts["orders_paid"]) == (3, 2)
    assert _by_status(counts)[LeadStatus.NEW] == 1
    assert {row["utm_source"] for row in counts["by_source"]} == {"instagram", "telegram"}
    # the admin module still exposes the same function
    from website.admin import funnel_counts as from_admin

    assert from_admin() == counts


def test_the_period_start_is_inclusive_and_its_end_exclusive(db):
    today = parse_period("today", now=NOW)
    visit = _visit("s-edge", INSIDE)
    _event(visit, EventName.PAGE_VIEW, today.date_from)
    _event(visit, EventName.PAGE_VIEW, today.date_to)
    _event(visit, EventName.PAGE_VIEW, today.date_from - timedelta(microseconds=1))
    assert funnel_counts(today.date_from, today.date_to)["page_views"] == 1


# --- recent test sessions -------------------------------------------------------------


def test_recent_tests_show_every_contact_state_newest_first(db):
    visit = _visit("s-tests", INSIDE, utm_source="owner", utm_campaign="phone-check")
    lead = _lead("+998977500975", INSIDE, name="Abdulkhamid")
    with_lead = _test(INSIDE, visit=visit, lead=lead, result_key="product", wants_contact=True)
    declined = _test(INSIDE - timedelta(minutes=10), result_key="andrologist", wants_contact=False)
    no_phone = _test(INSIDE - timedelta(minutes=20), result_key="legacy-key")
    not_finished = _test(INSIDE - timedelta(minutes=30), finished=False, lang="ru")
    _test(OUTSIDE, lead=lead)

    period = parse_period("7d", now=NOW)
    rows = recent_tests(period.date_from, period.date_to)

    assert [r["id"] for r in rows] == [
        str(s.pk) for s in (with_lead, declined, no_phone, not_finished)
    ]
    assert [r["contact"] for r in rows] == [
        CONTACT_LEAD,
        CONTACT_DECLINED,
        CONTACT_NO_PHONE,
        CONTACT_NOT_FINISHED,
    ]
    first = rows[0]
    assert first["lead"] == {"id": lead.pk, "name": "Abdulkhamid", "phone": "+998977500975"}
    assert (first["utm_source"], first["utm_campaign"]) == ("owner", "phone-check")
    assert first["finished"] is True and first["lang"] == "uz"
    titles = {
        spec.key: spec.title
        for spec in parse_definition(DEFINITION_PATH.read_text(encoding="utf-8")).results.values()
    }
    assert first["result_label"] == titles["product"].ru
    assert rows[2]["result_label"] == "legacy-key"  # unknown key: shown as is
    assert rows[3]["finished"] is False and rows[3]["lead"] is None
    assert rows[3]["utm_source"] == "" and rows[3]["lang"] == "ru"
    assert [r["contact"] for r in recent_tests(limit=2)] == [CONTACT_LEAD, CONTACT_DECLINED]
    uz = recent_tests(period.date_from, period.date_to, lang="uz")
    assert uz[0]["result_label"] == titles["product"].uz


def test_a_finished_test_with_contact_wanted_but_no_lead_left_no_phone(db):
    _test(INSIDE, wants_contact=True)
    assert recent_tests()[0]["contact"] == CONTACT_NO_PHONE


def test_result_labels_come_from_the_stored_definition_and_survive_a_broken_one(db):
    TestDefinition.objects.create(version=9, yaml_text="version: [not valid")
    _test(INSIDE, result_key="product")
    assert recent_tests()[0]["result_label"] == "product"


# --- recent visits --------------------------------------------------------------------


def test_recent_visits_show_test_state_lead_and_orders(db, variant):
    plain = _visit("s-plain", INSIDE, utm_source="google", landing_path="/ru")
    for _ in range(3):
        _event(plain, EventName.PAGE_VIEW, INSIDE)
    _event(plain, EventName.CHECKOUT_STARTED, INSIDE)
    started = _visit("s-started", INSIDE - timedelta(minutes=1))
    _test(INSIDE, visit=started, finished=False)
    finished = _visit("s-finished", INSIDE - timedelta(minutes=2), utm_campaign="autumn")
    tested_lead = _lead("+998903333333", INSIDE, name="Malika")
    _test(INSIDE - timedelta(minutes=5), visit=finished)  # an earlier try without a phone
    _test(INSIDE, visit=finished, lead=tested_lead)
    by_session = _visit("s-session", INSIDE - timedelta(minutes=3))
    session_lead = _lead("+998904444444", INSIDE, session_id="s-session")
    _order(session_lead, variant, INSIDE, visit=by_session)
    _order(session_lead, variant, INSIDE, OrderStatus.CANCELLED, visit=by_session)
    _visit("s-old", OUTSIDE)

    period = parse_period("7d", now=NOW)
    rows = recent_visits(period.date_from, period.date_to)

    assert [r["session"] for r in rows] == ["s-plain", "s-starte", "s-finish", "s-sessio"]
    first = rows[0]
    assert (first["utm_source"], first["landing_path"], first["page_views"]) == (
        "google",
        "/ru",
        3,
    )
    assert [r["test"] for r in rows] == [TEST_NONE, TEST_STARTED, TEST_FINISHED, TEST_NONE]
    assert rows[0]["lead"] is None and rows[1]["lead"] is None
    assert rows[2]["lead"] == {"id": tested_lead.pk, "name": "Malika", "phone": "+998903333333"}
    assert rows[2]["utm_campaign"] == "autumn"
    assert rows[3]["lead"]["id"] == session_lead.pk
    assert [r["orders"] for r in rows] == [0, 0, 0, 1]
    # the same lead the site's own resolution picks, visit by visit
    for row in rows:
        expected = lead_for_visit(Visit.objects.get(pk=row["id"]))
        assert (row["lead"] or {}).get("id") == (expected.pk if expected else None)


def test_a_visit_prefers_its_tested_lead_over_the_session_lead(db):
    visit = _visit("s-both", INSIDE)
    tested = _lead("+998905555555", INSIDE)
    _lead("+998906666666", INSIDE + timedelta(minutes=1), session_id="s-both")
    _test(INSIDE, visit=visit, lead=tested)
    assert recent_visits()[0]["lead"]["id"] == tested.pk == lead_for_visit(visit).pk


# --- no query per row -----------------------------------------------------------------


def _queries(fn) -> int:
    with CaptureQueriesContext(connection) as ctx:
        fn()
    return len(ctx.captured_queries)


def _add_traffic(n: int, variant: ProductVariant, offset: int) -> None:
    for i in range(offset, offset + n):
        visit = _visit(f"s-load-{i}", INSIDE, utm_source="instagram")
        _event(visit, EventName.PAGE_VIEW, INSIDE)
        lead = _lead(f"+99891{i:07d}", INSIDE, session_id=visit.session_id)
        _test(INSIDE, visit=visit, lead=lead if i % 2 else None, result_key="product")
        _order(lead, variant, INSIDE, visit=visit)


def test_the_report_runs_a_fixed_number_of_queries(db, variant):
    _add_traffic(2, variant, 0)
    few = [_queries(recent_tests), _queries(recent_visits), _queries(funnel_counts)]
    _add_traffic(12, variant, 2)
    many = [_queries(recent_tests), _queries(recent_visits), _queries(funnel_counts)]
    assert few == many
    tests_q, visits_q, counts_q = many
    assert tests_q <= 2 and visits_q <= 2 and counts_q <= 6
    assert len(recent_tests()) == len(recent_visits()) == 14
