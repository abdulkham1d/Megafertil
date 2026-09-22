"""Admin permissions for the website models (consultant vs admin), the funnel page,
and the public media view."""

from __future__ import annotations

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from leads.models import Lead
from website.models import (
    Article,
    EventName,
    FunnelEvent,
    Order,
    Product,
    ProductSection,
    ProductVariant,
    Review,
    SectionKey,
    TestDefinition,
    Visit,
)


@pytest.fixture
def review(db):
    return Review.objects.create(name="Malika", text_ru="Спасибо", rating=5)


@pytest.mark.django_db
def test_consultant_cannot_verify_reviews_or_approve_content(consultant_client, review, admin_user):
    url = reverse("admin:website_review_changelist") + "?verified=all"
    r = consultant_client.post(
        url, {"action": "verify", "_selected_action": [review.pk]}, follow=True
    )
    assert r.status_code == 200
    assert Review.objects.get(pk=review.pk).verified is False
    assert 'value="verify"' not in consultant_client.get(url).content.decode()
    section = ProductSection.objects.create(
        product=Product.main(), key=SectionKey.WHAT, text_ru="x"
    )
    url = reverse("admin:website_productsection_changelist")
    consultant_client.post(
        url, {"action": "approve", "_selected_action": [section.pk]}, follow=True
    )
    assert ProductSection.objects.get(pk=section.pk).approved is False
    definition = TestDefinition.objects.create(version=1, yaml_text="version: 1\n")
    url = reverse("admin:website_testdefinition_changelist")
    consultant_client.post(
        url, {"action": "approve", "_selected_action": [definition.pk]}, follow=True
    )
    assert TestDefinition.objects.get(pk=definition.pk).approved is False
    # and cannot edit prices
    variant = ProductVariant.objects.create(
        product=Product.main(), sku="MF-45", title_uz="45", title_ru="45", capsules=45
    )
    r = consultant_client.get(reverse("admin:website_productvariant_change", args=[variant.pk]))
    assert r.status_code == 200 and 'name="price"' not in r.content.decode()


@pytest.mark.django_db
def test_admin_verifies_reviews_and_approves(admin_client, admin_user, review):
    url = reverse("admin:website_review_changelist") + "?verified=all"
    r = admin_client.post(url, {"action": "verify", "_selected_action": [review.pk]}, follow=True)
    assert r.status_code == 200
    review.refresh_from_db()
    assert review.verified and review.verified_by == admin_user
    definition = TestDefinition.objects.create(version=1, yaml_text="version: 1\n")
    url = reverse("admin:website_testdefinition_changelist")
    admin_client.post(url, {"action": "approve", "_selected_action": [definition.pk]}, follow=True)
    assert TestDefinition.objects.get(pk=definition.pk).approved is True


@pytest.mark.django_db
def test_consultant_moves_orders_and_the_lead_follows(consultant_client, db):
    lead = Lead.objects.create(phone="+998901234567", source="landing", language="uz")
    variant = ProductVariant.objects.create(
        product=Product.main(), sku="MF-180", title_uz="180", title_ru="180", capsules=180
    )
    order = Order.objects.create(
        lead=lead,
        variant=variant,
        quantity=1,
        name="A",
        phone=lead.phone,
        region="andijan",
        delivery_method="post",
        lang="uz",
    )
    url = reverse("admin:website_order_changelist")
    r = consultant_client.post(
        url, {"action": "mark_paid", "_selected_action": [order.pk]}, follow=True
    )
    assert r.status_code == 200
    order.refresh_from_db()
    assert order.status == "paid" and order.paid_at is not None
    assert Lead.objects.get(pk=lead.pk).status == "paid"


@pytest.mark.django_db
def test_funnel_page_shows_the_counters_and_not_the_raw_events(admin_client, db):
    """The report the owner reads (TZ §13). The rows behind it stay out of the page."""
    visit = Visit.objects.create(session_id="s-funnel", utm_source="instagram")
    FunnelEvent.objects.create(
        visit=visit, event=EventName.PAGE_VIEW, path="/only-in-a-row", ts=timezone.now()
    )
    r = admin_client.get(reverse("admin:website_funnelevent_changelist"))
    assert r.status_code == 200
    body = r.content.decode()
    assert "Воронка" in body and "Визиты" in body and "Лиды по статусам" in body
    assert "instagram" in body  # counted by source
    assert "/only-in-a-row" not in body  # but not listed row by row


@pytest.mark.django_db
def test_media_view_streams_uploads_and_blocks_traversal(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    article = Article.objects.create(slug="a", category="lifestyle", title_ru="T")
    article.cover.save("cover.png", ContentFile(b"\x89PNG\r\n\x1a\nfake"), save=True)
    assert default_storage.exists(article.cover.name)
    client = Client()
    r = client.get(f"/media/{article.cover.name}")
    assert r.status_code == 200 and r["Content-Type"] == "image/png"
    assert b"".join(r.streaming_content) == b"\x89PNG\r\n\x1a\nfake"
    assert client.get("/media/../settings.py").status_code == 404
    assert client.get("/media/articles/missing.png").status_code == 404
