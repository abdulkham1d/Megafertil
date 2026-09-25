"""A finished test reaches its lead even when the visitor skipped «Ha» (owner's phone
check, 2026-09-24): the callback and order forms link the visit's unlinked finished
test and move the lead forward to test_done; an existing lead without utm picks up the
visit's attribution; conversion events are recorded once, by the server."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from leads.models import Lead, LeadStatus
from website.models import (
    FunnelEvent,
    Order,
    Product,
    ProductVariant,
    TestSubmission,
    Visit,
)
from website.services import LeadIn, link_finished_test, resolve_lead
from website.testing import seed_definition

BASE = "/api/public"
SESSION = "session-linking-1"
PHONE = "+998901112233"
UTM = {
    "utm_source": "owner",
    "utm_medium": "phone",
    "utm_campaign": "phone-check",
    "utm_content": "reel",
    "utm_term": "fertil",
}


def post(client: Client, path: str, body: dict):
    return client.post(f"{BASE}{path}", json.dumps(body), content_type="application/json")


@pytest.fixture(autouse=True)
def _cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def variant(db):
    return ProductVariant.objects.create(
        product=Product.main(),
        sku="MF-180",
        title_uz="180 kapsula",
        title_ru="180 капсул",
        capsules=180,
        price=450000,
    )


def finished_test(visit: Visit | None, *, lead: Lead | None = None, ago_min: int = 0):
    now = timezone.now() - timedelta(minutes=ago_min)
    submission = TestSubmission.objects.create(
        visit=visit,
        lead=lead,
        lang="uz",
        verdict="RECOMMEND_PRODUCT",
        result_key="product",
        kb_numbers=[79, 9],
        finished_at=now,
    )
    # started_at is auto_now_add: pin it so "most recent" is deterministic
    TestSubmission.objects.filter(pk=submission.pk).update(started_at=now)
    submission.refresh_from_db()
    return submission


def order_body(variant: ProductVariant, **extra) -> dict:
    return {
        "session_id": SESSION,
        "variant_id": variant.pk,
        "quantity": 1,
        "name": "Aziz",
        "phone": PHONE,
        "region": "tashkent_city",
        "district": "",
        "address": "Amir Temur 1",
        "delivery_method": "courier",
        "comment": "",
        "lang": "uz",
        **extra,
    }


# ------------------------------------------------------------------ callback


@pytest.mark.django_db
def test_callback_links_the_finished_test_and_moves_the_lead_to_test_done():
    visit = Visit.objects.create(session_id=SESSION, lang="uz")
    submission = finished_test(visit)
    r = post(Client(), "/leads", {"session_id": SESSION, "name": "Malika", "phone": PHONE})
    assert r.status_code == 201, r.content
    lead = Lead.objects.get()
    assert lead.status == LeadStatus.TEST_DONE
    submission.refresh_from_db()
    assert submission.lead == lead
    # the visitor never answered Ha / Yo'q: the linking does not invent an answer
    assert submission.wants_contact is None


@pytest.mark.django_db
def test_callback_after_a_real_test_without_ha(kb_entries, admin_user):
    """The owner's exact path: test finished, no Ha, then the consultation form."""
    seed_definition().approve(admin_user)
    client = Client()
    sid = post(client, "/test/sessions", {"session_id": SESSION, "lang": "uz"}).json()["id"]
    answers = {
        "planning": "both",
        "age_female": "a30_34",
        "age_male": "a35_44",
        "months_trying": "m6_12",
        "previous_pregnancies": "none",
        "diagnoses": "none",
        "serious_disease": "no",
        "pregnant": "no",
        "tests_done": "sperm_us",
        "sperm_quality": "normal",
        "amh": "unknown",
        "under_care": "no",
        "ivf_planned": "no",
        "stress": "medium",
        "sleep": "h6_7",
    }
    client.put(
        f"{BASE}/test/sessions/{sid}/answers",
        json.dumps({"answers": answers}),
        content_type="application/json",
    )
    assert post(client, f"/test/sessions/{sid}/finish", {"lang": "uz"}).status_code == 200
    post(client, "/leads", {"session_id": SESSION, "name": "Owner", "phone": PHONE})
    lead = Lead.objects.get()
    assert lead.status == LeadStatus.TEST_DONE
    assert list(lead.test_submissions.values_list("pk", flat=True)) == [
        TestSubmission.objects.get().pk
    ]


@pytest.mark.django_db
def test_only_the_most_recent_unlinked_finished_test_is_linked():
    visit = Visit.objects.create(session_id=SESSION)
    older = finished_test(visit, ago_min=30)
    newer = finished_test(visit, ago_min=5)
    unfinished = TestSubmission.objects.create(visit=visit, lang="uz")  # started, not finished
    post(Client(), "/leads", {"session_id": SESSION, "phone": PHONE})
    lead = Lead.objects.get()
    newer.refresh_from_db()
    older.refresh_from_db()
    unfinished.refresh_from_db()
    assert newer.lead == lead
    assert older.lead is None and unfinished.lead is None


@pytest.mark.django_db
def test_no_link_when_the_visits_finished_test_already_has_a_lead():
    first = Lead.objects.create(phone="+998905556677", source="landing", language="uz")
    first.advance_status(LeadStatus.TEST_DONE)
    visit = Visit.objects.create(session_id=SESSION)
    submission = finished_test(visit, lead=first)
    post(Client(), "/leads", {"session_id": SESSION, "phone": PHONE})
    other = Lead.objects.get(phone=PHONE)
    assert other.status == LeadStatus.NEW
    submission.refresh_from_db()
    assert submission.lead == first


@pytest.mark.django_db
def test_no_link_and_no_status_change_for_a_visit_without_a_finished_test():
    visit = Visit.objects.create(session_id=SESSION)
    TestSubmission.objects.create(visit=visit, lang="uz")  # abandoned mid-test
    post(Client(), "/leads", {"session_id": SESSION, "phone": PHONE})
    assert Lead.objects.get().status == LeadStatus.NEW
    assert link_finished_test(Lead.objects.get(), None) is None


@pytest.mark.django_db
def test_linking_is_forward_only():
    ahead = Lead.objects.create(phone=PHONE, source="landing", language="uz")
    ahead.advance_status(LeadStatus.ORDER_PLACED)
    closed = Lead.objects.create(phone="+998907778899", source="landing", language="uz")
    closed.status = LeadStatus.CLOSED
    closed.save()
    visit_a = Visit.objects.create(session_id=SESSION)
    visit_b = Visit.objects.create(session_id="session-linking-2")
    test_a = finished_test(visit_a)
    test_b = finished_test(visit_b)

    post(Client(), "/leads", {"session_id": SESSION, "phone": PHONE})
    post(Client(), "/leads", {"session_id": "session-linking-2", "phone": closed.phone})

    ahead.refresh_from_db()
    closed.refresh_from_db()
    test_a.refresh_from_db()
    test_b.refresh_from_db()
    assert test_a.lead == ahead and ahead.status == LeadStatus.ORDER_PLACED
    assert test_b.lead == closed and closed.status == LeadStatus.CLOSED


# ------------------------------------------------------------------ order


@pytest.mark.django_db
def test_order_links_the_finished_test_then_moves_on_to_order_placed(variant):
    visit = Visit.objects.create(session_id=SESSION)
    submission = finished_test(visit)
    r = post(Client(), "/orders", order_body(variant))
    assert r.status_code == 201, r.content
    order = Order.objects.get()
    submission.refresh_from_db()
    assert submission.lead == order.lead
    assert order.lead.status == LeadStatus.ORDER_PLACED


@pytest.mark.django_db
def test_repeat_order_links_the_test_and_keeps_repeat(variant):
    client = Client()
    post(client, "/orders", order_body(variant, session_id="session-first-order"))
    visit = Visit.objects.create(session_id=SESSION)
    submission = finished_test(visit)
    post(client, "/orders", order_body(variant))
    lead = Lead.objects.get()
    submission.refresh_from_db()
    assert submission.lead == lead and lead.status == LeadStatus.REPEAT


# ------------------------------------------------------------------ utm backfill


@pytest.mark.django_db
def test_existing_lead_without_utm_gets_the_visits_attribution():
    lead = Lead.objects.create(phone=PHONE, source="landing", language="uz")
    visit = Visit.objects.create(
        session_id=SESSION,
        referrer="https://instagram.com/",
        landing_path="/?utm_source=owner",
        **UTM,
    )
    resolved = resolve_lead(LeadIn(phone=PHONE, visit=visit))
    assert resolved.pk == lead.pk
    lead.refresh_from_db()
    assert {k: getattr(lead, k) for k in UTM} == UTM
    assert lead.referrer == "https://instagram.com/"
    assert lead.landing_path == "/?utm_source=owner"


@pytest.mark.django_db
def test_utm_backfill_through_the_callback_form():
    Lead.objects.create(phone=PHONE, source="landing", language="uz")
    post(Client(), "/leads", {"session_id": SESSION, "phone": PHONE, **UTM})
    lead = Lead.objects.get()
    assert lead.utm_source == "owner" and lead.utm_campaign == "phone-check"


@pytest.mark.django_db
def test_utm_backfill_never_overwrites():
    tagged = Lead.objects.create(
        phone=PHONE, source="landing", language="uz", utm_source="instagram"
    )
    untagged = Lead.objects.create(
        phone="+998907778899", source="landing", language="uz", landing_path="/test"
    )
    visit = Visit.objects.create(
        session_id=SESSION, referrer="https://t.me/", landing_path="/?utm_source=owner", **UTM
    )
    resolve_lead(LeadIn(phone=PHONE, visit=visit))
    resolve_lead(LeadIn(phone=untagged.phone, visit=visit))
    tagged.refresh_from_db()
    untagged.refresh_from_db()
    # a lead with any utm keeps its own attribution, empty fields included
    assert tagged.utm_source == "instagram"
    assert tagged.utm_campaign == "" and tagged.referrer == "" and tagged.landing_path == ""
    # a lead without utm gets the utm; its own landing path stays
    assert untagged.utm_source == "owner" and untagged.utm_term == "fertil"
    assert untagged.referrer == "https://t.me/" and untagged.landing_path == "/test"


@pytest.mark.django_db
def test_no_backfill_from_a_visit_without_utm():
    lead = Lead.objects.create(phone=PHONE, source="landing", language="uz")
    visit = Visit.objects.create(
        session_id=SESSION, referrer="https://google.com/", landing_path="/"
    )
    resolve_lead(LeadIn(phone=PHONE, visit=visit))
    lead.refresh_from_db()
    assert lead.referrer == "" and lead.landing_path == ""


# ------------------------------------------------------------------ events


@pytest.mark.django_db
def test_conversion_events_are_recorded_once_by_the_server(variant):
    client = Client()
    post(client, "/orders", order_body(variant))
    post(client, "/leads", {"session_id": SESSION, "phone": PHONE})
    # an old bundle (or anyone) reporting the same conversions from the browser
    r = post(
        client,
        "/events",
        {
            "session_id": SESSION,
            "events": [
                {"event": "order_placed", "path": "/order", "lang": "uz"},
                {"event": "callback_requested", "path": "/consultation", "lang": "uz"},
                {"event": "test_started", "path": "/test", "lang": "uz"},
                {"event": "test_finished", "path": "/test", "lang": "uz"},
                {"event": "page_view", "path": "/", "lang": "uz"},
            ],
        },
    )
    assert r.status_code == 204
    lead = Lead.objects.get()
    assert FunnelEvent.objects.filter(event="order_placed").count() == 1
    assert FunnelEvent.objects.filter(event="callback_requested").count() == 1
    assert not FunnelEvent.objects.filter(event__in=["test_started", "test_finished"]).exists()
    assert FunnelEvent.objects.get(event="order_placed").lead == lead
    assert FunnelEvent.objects.filter(event="page_view").count() == 1
    assert Visit.objects.get(session_id=SESSION).events_count == 3
