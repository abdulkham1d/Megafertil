"""Lead admin: the lead page shows the person's tests and orders read-only (no add, no
delete, no edit) with a link to each record; the list keeps ordering and search on name."""

from __future__ import annotations

import pytest
from django.utils import timezone

from leads.models import Lead, LeadStatus
from website.models import Order, Product, ProductVariant, TestSubmission


@pytest.fixture
def lead_with_history(db):
    lead = Lead.objects.create(
        name="Dilnoza", phone="+998901234567", source="landing", language="uz"
    )
    lead.advance_status(LeadStatus.ORDER_PLACED)
    submission = TestSubmission.objects.create(
        lead=lead,
        lang="uz",
        verdict="RECOMMEND_PRODUCT",
        result_key="product",
        wants_contact=True,
        finished_at=timezone.now(),
    )
    variant = ProductVariant.objects.create(
        product=Product.main(),
        sku="MF-180",
        title_uz="180 kapsula",
        title_ru="180 капсул",
        capsules=180,
        price=450000,
    )
    order = Order.objects.create(
        lead=lead,
        variant=variant,
        quantity=2,
        unit_price=450000,
        amount=900000,
        name="Dilnoza",
        phone=lead.phone,
        region="tashkent_city",
        delivery_method="courier",
        lang="uz",
    )
    return lead, submission, order


def change_url(lead: Lead) -> str:
    return f"/admin/leads/lead/{lead.pk}/change/"


@pytest.mark.django_db
@pytest.mark.parametrize("who", ["admin_client", "consultant_client"])
def test_lead_page_lists_tests_and_orders_read_only(request, who, lead_with_history):
    client = request.getfixturevalue(who)
    lead, submission, order = lead_with_history
    r = client.get(change_url(lead))
    assert r.status_code == 200
    html = r.content.decode()
    assert f"/admin/website/testsubmission/{submission.pk}/change/" in html
    assert f"/admin/website/order/{order.pk}/change/" in html
    assert 'id="test_submissions-group"' in html and 'id="orders-group"' in html
    # read-only: no editable inline inputs, no delete boxes, no "add another" row
    assert 'name="test_submissions-0-result_key"' not in html
    assert 'name="orders-0-quantity"' not in html
    assert 'name="orders-0-status"' not in html
    assert "test_submissions-0-DELETE" not in html and "orders-0-DELETE" not in html
    # no blank add row (jazzmin ids the last row "-empty" either way; the class marks it)
    assert "empty-form" not in html
    assert html.count('class="form-row has_original') == 2


@pytest.mark.django_db
def test_lead_can_still_be_saved_with_the_inlines(admin_client, lead_with_history):
    lead, submission, order = lead_with_history
    data = {
        "name": "Dilnoza K.",
        "phone": lead.phone,
        "source": lead.source,
        "language": lead.language,
        "status": lead.status,
        "assigned_to": "",
        "region": "",
        "district": "",
        "sex": "",
        "age": "",
        "interest": "",
        "session_id": "",
        "utm_source": "",
        "utm_medium": "",
        "utm_campaign": "",
        "utm_content": "",
        "utm_term": "",
        "referrer": "",
        "landing_path": "",
        "_save": "Save",
    }
    for prefix in ("test_submissions", "orders"):
        data |= {
            f"{prefix}-TOTAL_FORMS": "1",
            f"{prefix}-INITIAL_FORMS": "1",
            f"{prefix}-MIN_NUM_FORMS": "0",
            f"{prefix}-MAX_NUM_FORMS": "1000",
        }
    data["test_submissions-0-id"] = str(submission.pk)
    data["test_submissions-0-lead"] = str(lead.pk)
    data["orders-0-id"] = str(order.pk)
    data["orders-0-lead"] = str(lead.pk)
    r = admin_client.post(change_url(lead), data)
    assert r.status_code == 302, r.content.decode()[:2000]
    lead.refresh_from_db()
    order.refresh_from_db()
    submission.refresh_from_db()
    assert lead.name == "Dilnoza K."
    assert order.quantity == 2 and order.lead == lead and submission.lead == lead


@pytest.mark.django_db
def test_lead_list_orders_and_searches_by_name(admin_client, lead_with_history):
    Lead.objects.create(name="Aziz", phone="+998907654321", source="landing", language="ru")
    r = admin_client.get("/admin/leads/lead/", {"q": "Dilnoza"})
    assert r.status_code == 200
    assert list(r.context["cl"].result_list.values_list("name", flat=True)) == ["Dilnoza"]
    # the name column is a display column that still sorts on Lead.name
    columns = list(r.context["cl"].list_display)
    index = columns.index("person_name")  # includes the action checkbox column
    r = admin_client.get("/admin/leads/lead/", {"o": str(index)})
    assert r.status_code == 200
    assert list(r.context["cl"].result_list.values_list("name", flat=True)) == ["Aziz", "Dilnoza"]
