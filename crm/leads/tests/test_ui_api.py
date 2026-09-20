"""`/api/ui/leads`: session-only, consultant and admin may read, filters, detail with
submissions and orders."""

from __future__ import annotations

import pytest
from django.test import Client

from leads.models import Lead, LeadSource, LeadStatus
from website.models import Order, Product, ProductVariant, TestSubmission

BASE = "/api/ui/leads"

pytestmark = pytest.mark.django_db


@pytest.fixture
def leads():
    a = Lead.objects.create(
        name="Anna",
        phone="+998901111111",
        source=LeadSource.LANDING,
        language="ru",
        status=LeadStatus.TEST_DONE,
        utm_source="tg",
        landing_path="/ru/test",
    )
    b = Lead.objects.create(
        name="Bobur", phone="+998902222222", source=LeadSource.INBOUND, language="uz"
    )
    TestSubmission.objects.create(
        lead=a,
        lang="ru",
        answers={"planning": "both"},
        facts={"planning": "both"},
        verdict="RECOMMEND_PRODUCT",
        result_key="product",
        kb_numbers=[79, 9],
        wants_contact=True,
    )
    variant = ProductVariant.objects.create(
        product=Product.main(),
        sku="MF-180",
        title_uz="180",
        title_ru="180",
        capsules=180,
        price=1000,
    )
    Order.objects.create(
        lead=a,
        variant=variant,
        quantity=2,
        unit_price=1000,
        amount=2000,
        name="Anna",
        phone="+998901111111",
        region="tashkent_city",
        delivery_method="courier",
    )
    return a, b


def test_anonymous_is_rejected(leads):
    assert Client().get(BASE).status_code == 401


def test_list_filters_and_order(consultant_client, leads):
    a, b = leads
    body = consultant_client.get(BASE).json()
    assert [i["id"] for i in body["items"]] == [b.pk, a.pk]
    assert body["items"][1]["utm_source"] == "tg"

    def ids(query: str) -> list[int]:
        return [i["id"] for i in consultant_client.get(f"{BASE}?{query}").json()["items"]]

    assert ids("phone=90 111 11 11") == [a.pk]
    assert ids("status=test_done") == [a.pk]
    assert ids("source=inbound") == [b.pk]
    assert consultant_client.get(f"{BASE}?q=bob").json()["total"] == 1
    assert consultant_client.get(f"{BASE}?status=nope").status_code == 422


def test_detail_has_submissions_and_orders(admin_client, leads):
    a, _b = leads
    body = admin_client.get(f"{BASE}/{a.pk}").json()
    assert body["status"] == "test_done"
    assert body["submissions"][0]["verdict"] == "RECOMMEND_PRODUCT"
    assert body["submissions"][0]["answers"] == {"planning": "both"}
    assert body["orders"][0] == {
        **body["orders"][0],
        "sku": "MF-180",
        "quantity": 2,
        "amount": 2000,
        "currency": "UZS",
        "status": "new",
    }
    assert admin_client.get(f"{BASE}/999999").status_code == 404
