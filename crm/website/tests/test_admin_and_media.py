"""Admin permissions for the website models (consultant vs admin), the funnel page,
and the public media view."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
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
    TestSubmission,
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
    top_pages = body[body.index('id="top-pages"') :]
    assert "/only-in-a-row" in top_pages[: top_pages.index("</section>")]  # and by path
    assert 'id="result_list"' not in body  # but not listed row by row


@pytest.mark.django_db
@pytest.mark.parametrize("who", ["admin_client", "consultant_client"])
@pytest.mark.parametrize("period", [None, "today", "7d", "30d", "all", "bogus"])
def test_funnel_page_opens_for_both_roles_with_any_period(request, who, period):
    client = request.getfixturevalue(who)
    url = reverse("admin:website_funnelevent_changelist")
    r = client.get(url, {"period": period} if period is not None else {})
    assert r.status_code == 200  # ?period is not taken for a lookup (no ?e=1 redirect)
    body = r.content.decode()
    active = period if period in ("today", "7d", "30d", "all") else "30d"
    assert f'href="?period={active}" aria-current="page"' in body
    assert body.count('aria-current="page"') == 1
    assert 'id="recent-tests"' in body and 'id="recent-visits"' in body


@pytest.mark.django_db
def test_funnel_page_lists_the_latest_tests_and_visits_with_links(admin_client):
    """The owner took the test on his phone: the page shows that test with a link to
    his lead, and the visit it came from; older rows only under ?period=all."""
    visit = Visit.objects.create(
        session_id="s-owner", utm_source="owner", utm_campaign="phone-check", landing_path="/"
    )
    FunnelEvent.objects.create(
        visit=visit, event=EventName.PAGE_VIEW, path="/raw-event-path", ts=timezone.now()
    )
    lead = Lead.objects.create(
        name="Abdulkhamid", phone="+998977500975", source="landing", language="uz"
    )
    taken = TestSubmission.objects.create(
        visit=visit, lead=lead, lang="uz", result_key="product", finished_at=timezone.now()
    )
    declined = TestSubmission.objects.create(
        lang="ru", wants_contact=False, finished_at=timezone.now()
    )
    old = TestSubmission.objects.create(lang="ru")
    TestSubmission.objects.filter(pk=old.pk).update(started_at=timezone.now() - timedelta(days=45))
    url = reverse("admin:website_funnelevent_changelist")

    body = admin_client.get(url).content.decode()
    tests = body[body.index('id="recent-tests"') : body.index('id="recent-visits"')]
    visits = body[body.index('id="recent-visits"') :]
    lead_url = reverse("admin:leads_lead_change", args=[lead.pk])
    assert f'href="{lead_url}"' in tests and "Abdulkhamid, +998977500975" in tests
    assert reverse("admin:website_testsubmission_change", args=[taken.pk]) in tests
    assert reverse("admin:website_testsubmission_change", args=[declined.pk]) in tests
    assert "Declined" in tests or "Отказался" in tests
    assert "phone-check" in tests
    assert reverse("admin:website_testsubmission_change", args=[old.pk]) not in tests
    assert reverse("admin:website_visit_change", args=[visit.pk]) in visits
    assert f'href="{lead_url}"' in visits
    assert "/raw-event-path" not in tests + visits  # raw event rows stay hidden;
    assert 'id="result_list"' not in body  # the path is only counted (top / exit pages)

    everything = admin_client.get(url, {"period": "all"}).content.decode()
    assert reverse("admin:website_testsubmission_change", args=[old.pk]) in everything


@pytest.mark.django_db
def test_funnel_page_queries_do_not_grow_with_rows(admin_client):
    url = reverse("admin:website_funnelevent_changelist")

    def add(n: int, start: int) -> None:
        for i in range(start, start + n):
            visit = Visit.objects.create(session_id=f"s-q-{i}", utm_source="instagram")
            lead = Lead.objects.create(phone=f"+99890{i:07d}", source="landing", language="uz")
            TestSubmission.objects.create(visit=visit, lead=lead, lang="uz")

    def count() -> int:
        with CaptureQueriesContext(connection) as ctx:
            assert admin_client.get(url).status_code == 200
        return len(ctx.captured_queries)

    add(2, 0)
    admin_client.get(url)  # warm the per-process caches (content types, permissions)
    few = count()
    add(12, 2)
    assert count() == few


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
