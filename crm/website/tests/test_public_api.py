"""Public website API (`/api/public/*`): content gates, the free test end to end on the
routing engine, orders, events, callbacks, honeypot, rate limiting, proxy address."""

from __future__ import annotations

import json

import pytest
from django.core.cache import cache
from django.test import Client, RequestFactory

from leads.models import Lead
from website.models import (
    FAQ,
    Article,
    FunnelEvent,
    Order,
    Product,
    ProductSection,
    ProductVariant,
    Review,
    SectionKey,
    TestDefinition,
    TestSubmission,
)
from website.security import client_ip, enforce_rate_limit, rate_key
from website.testing import seed_definition

BASE = "/api/public"
ATTR = {
    "session_id": "session-abcdef",
    "utm_source": "instagram",
    "utm_campaign": "reel-1",
    "landing_path": "/?utm_source=instagram",
}

FULL_ANSWERS = {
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


def post(client: Client, path: str, body: dict, **extra):
    return client.post(f"{BASE}{path}", json.dumps(body), content_type="application/json", **extra)


def put(client: Client, path: str, body: dict):
    return client.put(f"{BASE}{path}", json.dumps(body), content_type="application/json")


@pytest.fixture(autouse=True)
def _cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def approved_definition(db, admin_user):
    row = seed_definition()
    row.approve(admin_user)
    return row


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


# ------------------------------------------------------------------ content


@pytest.mark.django_db
def test_content_endpoints_only_expose_gated_content(admin_user, variant):
    client = Client()
    r = client.get(f"{BASE}/content/settings?lang=ru")
    assert r.status_code == 200 and r.json()["currency"] == "UZS"
    product = Product.main()
    ProductSection.objects.create(
        product=product, key=SectionKey.USAGE, text_ru="По одной", source_kb=515
    )
    approved = ProductSection.objects.create(
        product=product, key=SectionKey.WHAT, text_ru="Комплекс", text_uz="Kompleks"
    )
    approved.approve(admin_user)
    ProductVariant.objects.create(
        product=product, sku="OLD", title_uz="x", title_ru="x", capsules=1, active=False
    )
    body = client.get(f"{BASE}/content/product?lang=uz").json()
    assert [s["key"] for s in body["sections"]] == ["what"]
    assert body["sections"][0]["text"] == "Kompleks"
    assert [v["sku"] for v in body["variants"]] == ["MF-180"] and body["variants"][0][
        "price"
    ] == 450000
    assert body["variants"][0]["title"] == "180 kapsula"
    FAQ.objects.create(question_ru="Q1", answer_ru="A1", published_ru=True)
    FAQ.objects.create(
        question_ru="Q2",
        answer_ru="A2",
        question_uz="S2",
        answer_uz="J2",
        published_ru=True,
        published_uz=True,
    )
    assert [f["question"] for f in client.get(f"{BASE}/content/faq?lang=ru").json()] == ["Q1", "Q2"]
    assert [f["question"] for f in client.get(f"{BASE}/content/faq?lang=uz").json()] == ["S2"]
    Review.objects.create(name="A", text_ru="hidden")
    verified = Review.objects.create(name="B", city="Tashkent", text_ru="shown")
    verified.verify(admin_user)
    reviews = client.get(f"{BASE}/content/reviews?lang=ru").json()
    assert [rv["name"] for rv in reviews] == ["B"]
    Article.objects.create(
        slug="ru-only",
        category="lifestyle",
        title_ru="Статья",
        lead_ru="l",
        body_ru="<p>b</p>",
        published_ru=True,
    )
    Article.objects.create(slug="draft", category="sleep", title_ru="Черновик")
    page = client.get(f"{BASE}/content/articles?lang=ru").json()
    assert [a["slug"] for a in page["items"]] == ["ru-only"] and page["total"] == 1
    assert client.get(f"{BASE}/content/articles?lang=uz").json()["items"] == []
    assert client.get(f"{BASE}/content/articles?lang=ru&category=sleep").json()["items"] == []
    detail = client.get(f"{BASE}/content/articles/ru-only?lang=ru").json()
    assert detail["body_html"] == "<p>b</p>"
    assert client.get(f"{BASE}/content/articles/ru-only?lang=uz").status_code == 404
    assert client.get(f"{BASE}/content/articles/draft?lang=ru").status_code == 404


# ------------------------------------------------------------------ test


@pytest.mark.django_db
def test_definition_is_hidden_until_approved_or_previewed(db, settings):
    client = Client()
    body = client.get(f"{BASE}/test/definition?lang=uz").json()
    assert body["available"] is False and body["draft"] is True and body["questions"] == []
    assert TestDefinition.objects.count() == 1  # seeded from the repo file
    assert post(client, "/test/sessions", {**ATTR, "lang": "uz"}).status_code == 409
    settings.WEBSITE_TEST_PREVIEW = True
    body = client.get(f"{BASE}/test/definition?lang=ru").json()
    assert body["available"] is True and body["draft"] is True
    assert len(body["questions"]) == 15 and body["questions"][0]["text"] == "Кто планирует ребёнка?"


@pytest.mark.django_db
def test_full_test_flow_product_result_and_contact(approved_definition, kb_entries):
    client = Client()
    r = post(client, "/test/sessions", {**ATTR, "lang": "ru"})
    assert r.status_code == 201, r.content
    session = r.json()
    assert session["finished"] is False and session["answered"] == []
    sid = session["id"]
    assert FunnelEvent.objects.filter(event="test_started").exists()

    r = put(
        client,
        f"/test/sessions/{sid}/answers",
        {"answers": {"planning": "both", "age_female": "a30_34"}},
    )
    assert r.status_code == 200 and r.json()["answered"] == ["age_female", "planning"]
    assert (
        put(client, f"/test/sessions/{sid}/answers", {"answers": {"planning": "alien"}}).status_code
        == 422
    )
    assert (
        put(client, f"/test/sessions/{sid}/answers", {"answers": {"nope": "x"}}).status_code == 422
    )
    r = put(client, f"/test/sessions/{sid}/answers", {"answers": FULL_ANSWERS})
    assert r.status_code == 200 and len(r.json()["answered"]) == 15

    r = post(client, f"/test/sessions/{sid}/finish", {"lang": "ru"})
    assert r.status_code == 200, r.content
    result = r.json()
    assert result["result_key"] == "product" and result["cta"] == "product" and result["kb"] == [79]
    assert result["paragraphs"] == [kb_entries[79].answer_ru]
    assert result["no_guarantee"] == kb_entries[9].answer_ru  # rule 8
    submission = TestSubmission.objects.get(pk=sid)
    assert submission.verdict == "RECOMMEND_PRODUCT" and submission.facts["planning"] == "both"
    assert submission.lifestyle == {"stress": "medium", "sleep": "h6_7"}
    # idempotent finish, no more answers
    assert (
        post(client, f"/test/sessions/{sid}/finish", {"lang": "ru"}).json()["result_key"]
        == "product"
    )
    assert (
        put(client, f"/test/sessions/{sid}/answers", {"answers": {"stress": "low"}}).status_code
        == 409
    )
    # the site never computes a probability: the title is a next step, the only "%"
    # is inside the client's own Q9 no-guarantee line
    assert "%" not in result["title"] and all("%" not in p for p in result["paragraphs"])

    r = post(
        client,
        f"/test/sessions/{sid}/contact",
        {"name": "Dilnoza", "phone": "+998 90 123 45 67", "wants_contact": True},
    )
    assert r.status_code == 200 and r.json() == {"ok": True}
    lead = Lead.objects.get()
    assert (
        lead.phone == "+998901234567"
        and lead.status == "test_done"
        and lead.utm_source == "instagram"
    )
    assert TestSubmission.objects.get(pk=sid).lead == lead
    # a second contact updates the same lead
    post(
        client,
        f"/test/sessions/{sid}/contact",
        {"name": "Dilnoza K.", "phone": "+998901234567", "wants_contact": True},
    )
    assert Lead.objects.count() == 1 and Lead.objects.get().name == "Dilnoza K."


@pytest.mark.django_db
def test_hard_stop_result_has_no_product_cta_and_uz_falls_back_to_draft(
    approved_definition, kb_entries
):
    client = Client()
    sid = post(client, "/test/sessions", {**ATTR, "lang": "uz"}).json()["id"]
    put(
        client, f"/test/sessions/{sid}/answers", {"answers": {**FULL_ANSWERS, "diagnoses": "tubal"}}
    )
    result = post(client, f"/test/sessions/{sid}/finish", {"lang": "uz"}).json()
    assert (
        result["cta"] == "consult" and result["result_key"] == "specialist" and result["kb"] == [78]
    )
    assert result["no_guarantee"] == ""
    # Q78 has no approved Uzbek text: the definition's draft line is shown instead
    assert result["paragraphs"] == [
        "Biz sizni darhol oliy toifali profil mutaxassisiga yoʻnaltiramiz."
    ]
    assert TestSubmission.objects.get(pk=sid).verdict == "ESCALATE_HUMAN"


@pytest.mark.django_db
def test_product_result_without_the_no_guarantee_line_offers_no_order(
    approved_definition, kb_entries, admin_user
):
    """Rule 8: no product close without Q9. In Uzbek, Q9 is shown only once its Uzbek
    text is approved; until then the result offers a consultation, not an order."""
    client = Client()
    sid = post(client, "/test/sessions", {**ATTR, "lang": "uz"}).json()["id"]
    put(client, f"/test/sessions/{sid}/answers", {"answers": FULL_ANSWERS})
    result = post(client, f"/test/sessions/{sid}/finish", {"lang": "uz"}).json()
    assert result["result_key"] == "product" and result["no_guarantee"] == ""
    assert result["cta"] == "consult"
    assert TestSubmission.objects.get(pk=sid).verdict == "RECOMMEND_PRODUCT"

    q9 = kb_entries[9]
    q9.save_uz_draft(admin_user, "Kafolat bormi?", "Mutaxassis 100% kafolat bermaydi.")
    assert q9.approve_uz(admin_user)
    result = post(client, f"/test/sessions/{sid}/finish", {"lang": "uz"}).json()
    assert result["cta"] == "product" and result["no_guarantee"] == q9.answer_uz


@pytest.mark.django_db
def test_contact_no_and_honeypot(approved_definition, kb_entries):
    client = Client()
    sid = post(client, "/test/sessions", {**ATTR, "lang": "ru"}).json()["id"]
    assert (
        post(
            client,
            f"/test/sessions/{sid}/contact",
            {"wants_contact": True, "phone": "+998901234567"},
        ).status_code
        == 409
    )
    put(client, f"/test/sessions/{sid}/answers", {"answers": FULL_ANSWERS})
    post(client, f"/test/sessions/{sid}/finish", {"lang": "ru"})
    assert (
        post(client, f"/test/sessions/{sid}/contact", {"wants_contact": False}).status_code == 200
    )
    assert TestSubmission.objects.get(pk=sid).wants_contact is False and Lead.objects.count() == 0
    r = post(
        client,
        f"/test/sessions/{sid}/contact",
        {"wants_contact": True, "phone": "+998901234567", "website": "http://spam"},
    )
    assert r.status_code == 200 and Lead.objects.count() == 0
    assert (
        post(
            client, f"/test/sessions/{sid}/contact", {"wants_contact": True, "phone": "12"}
        ).status_code
        == 422
    )
    assert (
        post(
            client, "/test/sessions/00000000-0000-0000-0000-000000000000/finish", {"lang": "ru"}
        ).status_code
        == 404
    )


# ------------------------------------------------------------------ orders


@pytest.mark.django_db
def test_orders(variant):
    client = Client()
    body = {
        **ATTR,
        "variant_id": variant.pk,
        "quantity": 2,
        "name": " Aziz ",
        "phone": "90 765 43 21",
        "region": "tashkent_city",
        "district": "Yunusobod",
        "address": "Amir Temur 1",
        "delivery_method": "courier",
        "comment": "",
        "lang": "uz",
    }
    r = post(client, "/orders", body)
    assert r.status_code == 201, r.content
    assert r.json()["amount"] == 900000 and r.json()["currency"] == "UZS"
    order = Order.objects.get()
    assert (
        order.name == "Aziz"
        and order.phone == "+998907654321"
        and order.lead.status == "order_placed"
    )
    assert order.visit.utm_source == "instagram"
    assert post(client, "/orders", {**body, "quantity": 0}).status_code == 422
    assert post(client, "/orders", {**body, "region": "moscow"}).status_code == 422
    assert post(client, "/orders", {**body, "phone": "123"}).status_code == 422
    assert post(client, "/orders", {**body, "variant_id": 999}).status_code == 404
    r = post(client, "/orders", {**body, "website": "bot"})
    assert (
        r.status_code == 201 and Order.objects.count() == 1
    )  # honeypot: same shape, nothing stored


# ------------------------------------------------------------------ events / leads


@pytest.mark.django_db
def test_events_and_callback(approved_definition, kb_entries):
    client = Client()
    r = post(
        client,
        "/events",
        {
            **ATTR,
            "events": [
                {"event": "page_view", "path": "/", "lang": "uz"},
                {"event": "viewed_product", "path": "/megafertil", "lang": "uz"},
            ],
        },
    )
    assert r.status_code == 204
    assert (
        FunnelEvent.objects.count() == 2
        and FunnelEvent.objects.first().visit.session_id == ATTR["session_id"]
    )
    assert post(client, "/events", {**ATTR, "events": [{"event": "hack"}]}).status_code == 422
    assert (
        post(client, "/events", {**ATTR, "events": [{"event": "page_view"}] * 21}).status_code
        == 422
    )
    assert (
        post(client, "/events", {"session_id": "x", "events": [{"event": "page_view"}]}).status_code
        == 422
    )
    r = post(client, "/leads", {**ATTR, "name": "Malika", "phone": "+998901234567", "lang": "ru"})
    assert r.status_code == 201 and r.json() == {"ok": True}
    lead = Lead.objects.get()
    assert lead.name == "Malika" and lead.utm_campaign == "reel-1"
    assert FunnelEvent.objects.filter(event="callback_requested", lead=lead).exists()
    # later events of the same session carry the lead
    post(client, "/events", {**ATTR, "events": [{"event": "page_view", "path": "/faq"}]})
    assert FunnelEvent.objects.filter(path="/faq").get().lead == lead
    assert (
        post(client, "/leads", {**ATTR, "phone": "+998901234567", "website": "x"}).status_code
        == 201
    )
    assert Lead.objects.count() == 1


# ------------------------------------------------------------------ protection


@pytest.mark.django_db
def test_write_rate_limit_returns_429(settings):
    settings.PUBLIC_RATE_LIMITS = {"write": (3, 600), "autosave": (300, 600)}
    client = Client()
    for _ in range(3):
        assert post(client, "/leads", {**ATTR, "phone": "+998901234567"}).status_code == 201
    r = post(client, "/leads", {**ATTR, "phone": "+998901234567"})
    assert r.status_code == 429
    # another address is not affected
    assert (
        post(
            client, "/leads", {**ATTR, "phone": "+998901234567"}, REMOTE_ADDR="10.0.0.9"
        ).status_code
        == 201
    )


def test_client_ip_trusts_only_our_proxies(settings):
    factory = RequestFactory()
    settings.PUBLIC_TRUSTED_PROXIES = 1
    request = factory.get(
        "/", HTTP_X_FORWARDED_FOR="1.1.1.1, 203.0.113.7", REMOTE_ADDR="172.18.0.5"
    )
    assert (
        client_ip(request) == "203.0.113.7"
    )  # the last hop our proxy appended, not the spoofed one
    settings.PUBLIC_TRUSTED_PROXIES = 0
    assert client_ip(request) == "172.18.0.5"
    settings.PUBLIC_TRUSTED_PROXIES = 3
    assert client_ip(request) == "172.18.0.5"  # fewer hops than trusted: fall back
    assert rate_key("2001:db8:1234:5678:aaaa:bbbb:cccc:dddd") == "2001:db8:1234:5678::/64"
    assert rate_key("203.0.113.7") == "203.0.113.7" and rate_key("garbage") == "garbage"


def test_rate_limit_fails_open_when_cache_is_down(settings, monkeypatch):
    from website import security

    class Broken:
        def add(self, *a, **k):
            raise ConnectionError("redis down")

    monkeypatch.setattr(security, "cache", Broken())
    request = RequestFactory().post("/", REMOTE_ADDR="1.2.3.4")
    enforce_rate_limit(request)  # no exception


@pytest.mark.django_db
def test_public_api_needs_no_token_and_no_other_api_is_served(kb_entries):
    client = Client()
    assert client.get(f"{BASE}/content/faq").status_code == 200
    # the agent worker API and the CRM UI API were removed (owner, 2026-10-15)
    assert client.get("/api/kb/status").status_code == 404
    assert client.get("/api/ui/kb/meta").status_code == 404
    assert client.get("/api/leads/call-language").status_code == 404
