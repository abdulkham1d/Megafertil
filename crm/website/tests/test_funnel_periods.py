"""The funnel report's period: the buttons (review at 390px, 2026-09-25: the grey outline
buttons were 2.4:1 and the active one white on grey 2.6:1; they use the admin's indigo,
core/admin.css, filled for the period in force, which is also marked aria-current), the
?from=&to= date range (B4-1) and the page's sections for both roles."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse
from django.utils import timezone

from leads.models import Lead
from website.analytics import RANGE, choose_period, parse_period
from website.models import Order, Product, ProductVariant, TestSubmission

TASHKENT = ZoneInfo("Asia/Tashkent")
NOW = datetime(2026, 9, 24, 10, 0, tzinfo=TASHKENT)
URL_NAME = "admin:website_funnelevent_changelist"
SECTIONS = ("conversion", "orders", "top-pages", "landings", "exit-pages")
TABLE_SECTIONS = ("conversion", "top-pages", "landings", "exit-pages")


def period_links(body: str) -> dict[str, str]:
    """period key -> the link's opening tag, from the report's period bar."""
    bar = body[body.index('class="funnel-periods"') :]
    bar = bar[: bar.index("</nav>")]
    return {
        m.group(2): m.group(0)
        for m in re.finditer(r'<a class="([^"]*)" href="\?period=([^"]+)"[^>]*>', bar)
    }


@pytest.mark.django_db
@pytest.mark.parametrize("period", ["today", "7d", "30d", "all"])
def test_the_active_period_is_a_filled_indigo_button(admin_client, period):
    body = admin_client.get(
        reverse("admin:website_funnelevent_changelist"), {"period": period}
    ).content.decode()
    links = period_links(body)
    assert set(links) == {"today", "7d", "30d", "all"}
    for key, tag in links.items():
        classes = re.search(r'class="([^"]*)"', tag).group(1).split()
        assert "btn-outline-secondary" not in classes
        if key == period:
            assert "btn-primary" in classes and 'aria-current="page"' in tag
        else:
            assert "btn-outline-primary" in classes and "aria-current" not in tag


# --- ?from=&to= -----------------------------------------------------------------------


def test_no_dates_keep_the_period_and_nothing_is_rejected():
    for value in (None, "7d"):
        chosen, rejected = choose_period(value, None, None, now=NOW)
        assert chosen == parse_period(value, now=NOW) and rejected is False
    chosen, rejected = choose_period("all", "", "  ", now=NOW)
    assert chosen.key == "all" and rejected is False


def test_a_range_is_whole_tashkent_days_with_both_ends_included():
    chosen, rejected = choose_period("7d", "2026-09-01", "2026-09-10", now=NOW)
    assert rejected is False and chosen.key == RANGE
    assert chosen.date_from == datetime(2026, 9, 1, tzinfo=TASHKENT)
    assert chosen.date_to == datetime(2026, 9, 11, tzinfo=TASHKENT)
    assert (chosen.first_day, chosen.last_day) == (date(2026, 9, 1), date(2026, 9, 10))


def test_an_open_ended_or_reversed_range():
    since, _ = choose_period(None, "2026-09-20", "", now=NOW)
    assert (since.first_day, since.last_day) == (date(2026, 9, 20), date(2026, 9, 24))
    until, _ = choose_period(None, None, "2026-09-10", now=NOW)
    assert (until.date_from, until.last_day) == (None, date(2026, 9, 10))
    swapped, rejected = choose_period(None, "2026-09-10", "2026-09-01", now=NOW)
    assert (swapped.first_day, swapped.last_day, rejected) == (
        date(2026, 9, 1),
        date(2026, 9, 10),
        False,
    )


@pytest.mark.parametrize(
    ("date_from", "date_to"),
    [
        ("2026-13-01", ""),
        ("2026-02-30", "2026-03-01"),
        ("yesterday", "2026-09-10"),
        ("2026-09-01", "10.09.2026"),
        ("20260901", ""),
        ("1999-12-31", ""),
        ("", "2101-01-01"),
        ("2026-09-01T00:00", ""),
    ],
)
def test_a_malformed_date_falls_back_to_the_period(date_from, date_to):
    chosen, rejected = choose_period(None, date_from, date_to, now=NOW)
    assert rejected is True and chosen == parse_period(None, now=NOW)
    week, rejected = choose_period("7d", date_from, date_to, now=NOW)
    assert rejected is True and week.key == "7d"


# --- the page -------------------------------------------------------------------------


def _get(client, **params) -> str:
    r = client.get(reverse(URL_NAME), params)
    assert r.status_code == 200  # ?from / ?to are not taken for lookups (no ?e=1 redirect)
    return r.content.decode()


def _section(body: str, section_id: str) -> str:
    start = body.index(f'id="{section_id}"')
    return body[start : body.index("</section>", start)]


def _input_value(body: str, name: str) -> str:
    tag = re.search(rf'<input[^>]*name="{name}"[^>]*>', body).group(0)
    return re.search(r'value="([^"]*)"', tag).group(1)


@pytest.mark.django_db
@pytest.mark.parametrize("who", ["admin_client", "consultant_client"])
def test_the_page_opens_with_and_without_a_range_for_both_roles(request, who):
    client = request.getfixturevalue(who)
    plain = _get(client)
    for section in SECTIONS:
        assert f'id="{section}"' in plain
    today = timezone.localdate()
    assert _input_value(plain, "from") == (today - timedelta(days=29)).isoformat()
    assert _input_value(plain, "to") == today.isoformat()

    ranged = _get(client, **{"from": "2026-09-01", "to": "2026-09-10"})
    assert "aria-current" not in ranged  # no period button is in force
    assert (_input_value(ranged, "from"), _input_value(ranged, "to")) == (
        "2026-09-01",
        "2026-09-10",
    )
    assert "01.09.2026 – 10.09.2026" in ranged
    assert 'id="funnel-range-invalid"' not in ranged
    for section in SECTIONS:
        assert f'id="{section}"' in ranged


@pytest.mark.django_db
@pytest.mark.parametrize("who", ["admin_client", "consultant_client"])
@pytest.mark.parametrize(
    ("params", "active"),
    [
        ({"from": "2026-13-01"}, "30d"),
        ({"from": "bogus", "to": "2026-09-10"}, "30d"),
        ({"to": "31.12.2026", "period": "7d"}, "7d"),
    ],
)
def test_a_malformed_date_on_the_page_falls_back_and_says_so(request, who, params, active):
    body = _get(request.getfixturevalue(who), **params)
    assert f'href="?period={active}" aria-current="page"' in body
    assert body.count('aria-current="page"') == 1
    assert 'id="funnel-range-invalid"' in body


@pytest.mark.django_db
def test_the_range_decides_which_rows_are_counted(admin_client):
    today = timezone.localdate()
    inside = TestSubmission.objects.create(lang="uz")
    outside = TestSubmission.objects.create(lang="ru")
    TestSubmission.objects.filter(pk=outside.pk).update(
        started_at=timezone.now() - timedelta(days=3)
    )
    body = _get(admin_client, **{"from": today.isoformat(), "to": today.isoformat()})
    tests = _section(body, "recent-tests")
    assert reverse("admin:website_testsubmission_change", args=[inside.pk]) in tests
    assert reverse("admin:website_testsubmission_change", args=[outside.pk]) not in tests
    earlier = (today - timedelta(days=5)).isoformat()
    body = _get(admin_client, **{"from": earlier, "to": earlier})
    assert reverse("admin:website_testsubmission_change", args=[inside.pk]) not in body


@pytest.mark.django_db
def test_every_new_table_has_a_header_row_for_the_phone_cards(admin_client):
    """Below 576px core/admin.js labels the cells of `.funnel-recent table` from its
    thead; a table without one would stay a sideways-scrolling box."""
    body = _get(admin_client, period="all")
    for section_id in TABLE_SECTIONS:
        assert re.search(rf'<section class="[^"]*\bfunnel-recent\b[^"]*" id="{section_id}"', body)
        section = _section(body, section_id)
        assert "<thead>" in section and "<th" in section and "<tbody>" in section


@pytest.mark.django_db
def test_the_average_cheque_is_a_dash_until_an_order_has_a_price(admin_client):
    lead = Lead.objects.create(phone="+998901234000", source="landing", language="uz")
    variant = ProductVariant.objects.create(
        product=Product.main(), sku="MF-180", title_uz="180", title_ru="180", capsules=180
    )
    fields = {
        "lead": lead,
        "variant": variant,
        "name": "A",
        "phone": lead.phone,
        "region": "andijan",
        "delivery_method": "post",
        "lang": "uz",
    }
    Order.objects.create(**fields)
    cheque = _section(_get(admin_client), "orders")
    assert re.search(r'id="avg-cheque"[^>]*>\s*—', cheque)
    Order.objects.create(amount=450000, **fields)
    cheque = _section(_get(admin_client), "orders")
    assert re.search(r'id="avg-cheque"[^>]*>\s*450\D000', cheque)
