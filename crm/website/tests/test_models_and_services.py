"""Website domain rules: forward-only lead pipeline, one lead per person, order
placement with price snapshot and notification, content gates (approved / verified /
published), test definition checksum voids approval, the status data migration."""

from __future__ import annotations

import importlib

import pytest
from django.apps import apps as django_apps
from django.core import mail
from django.core.cache import cache

from leads.models import Lead, LeadSource, LeadStatus
from website.models import (
    FAQ,
    Article,
    Order,
    Product,
    ProductSection,
    ProductVariant,
    Review,
    SectionKey,
    SiteSettings,
    TestDefinition,
    TestSubmission,
    Visit,
)
from website.services import (
    AttributionIn,
    LeadIn,
    OrderIn,
    get_or_create_visit,
    place_order,
    record_events,
    resolve_lead,
)
from website.tasks import notify_manager


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def variant(db) -> ProductVariant:
    product = Product.main()
    return ProductVariant.objects.create(
        product=product,
        sku="MF-180",
        title_uz="180 kapsula",
        title_ru="180 капсул",
        capsules=180,
        price=450000,
    )


@pytest.fixture
def visit(db) -> Visit:
    return get_or_create_visit(
        AttributionIn(
            session_id="sess-1",
            lang="uz",
            utm_source="instagram",
            utm_campaign="reel-7",
            landing_path="/?utm_source=instagram",
        )
    )


# ------------------------------------------------------------------ leads


@pytest.mark.django_db
def test_lead_status_only_moves_forward_and_closed_is_terminal():
    lead = Lead.objects.create(phone="+998901234567", source=LeadSource.LANDING, language="uz")
    assert lead.advance_status(LeadStatus.TEST_DONE) is True
    assert lead.advance_status(LeadStatus.NEW) is False  # backwards refused
    assert lead.advance_status(LeadStatus.ORDER_PLACED) is True
    assert lead.advance_status(LeadStatus.QUALIFIED) is False
    lead.status = LeadStatus.CLOSED
    lead.save()
    assert lead.advance_status(LeadStatus.PAID) is False
    assert Lead.objects.get(pk=lead.pk).status == LeadStatus.CLOSED


@pytest.mark.django_db
def test_visit_attribution_is_first_touch_only(visit):
    again = get_or_create_visit(AttributionIn(session_id="sess-1", utm_source="facebook"))
    assert again.pk == visit.pk and again.utm_source == "instagram"
    assert again.attribution()["utm_campaign"] == "reel-7"


@pytest.mark.django_db
def test_resolve_lead_by_session_then_phone_then_create(visit):
    first = resolve_lead(LeadIn(phone="+998901234567", name="Dilnoza", lang="uz", visit=visit))
    assert first.utm_source == "instagram" and first.session_id == "sess-1"
    assert first.status == LeadStatus.NEW
    # same phone from another visit: the same lead, name kept, no duplicate
    other = get_or_create_visit(AttributionIn(session_id="sess-2", utm_source="facebook"))
    same = resolve_lead(LeadIn(phone="+998901234567", name="", lang="ru", visit=other))
    assert same.pk == first.pk and same.name == "Dilnoza" and same.utm_source == "instagram"
    assert Lead.objects.count() == 1
    # a test session that already has a lead wins over the phone lookup
    submission = TestSubmission.objects.create(visit=visit, lang="uz", lead=first)
    via_session = resolve_lead(
        LeadIn(phone="+998900000000", name="X", lang="uz"), submission=submission
    )
    assert via_session.pk == first.pk and via_session.name == "X"
    # a new phone creates a new lead with extra profile fields
    new = resolve_lead(
        LeadIn(phone="+998907654321", lang="ru", visit=other, extra={"region": "tashkent_city"})
    )
    assert new.pk != first.pk and new.region == "tashkent_city" and new.utm_source == "facebook"


# ------------------------------------------------------------------ orders


@pytest.mark.django_db
def test_place_order_snapshots_price_moves_lead_and_notifies(variant, visit, settings, caplog):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    SiteSettings.load()
    order = place_order(
        OrderIn(
            variant=variant,
            quantity=2,
            name="Aziz",
            phone="+998901112233",
            region="tashkent_city",
            district="Yunusobod",
            address="Amir Temur 1",
            delivery_method="courier",
            comment="",
            lang="uz",
        ),
        visit,
    )
    assert order.unit_price == 450000 and order.amount == 900000 and order.currency == "UZS"
    assert order.lead.status == LeadStatus.ORDER_PLACED and order.lead.interest == "MF-180"
    assert order.visit == visit and str(order.public_id)
    assert visit.events.filter(event="order_placed", lead=order.lead).exists()
    variant.price = 500000
    variant.save()
    second = place_order(
        OrderIn(
            variant=variant,
            quantity=1,
            name="Aziz",
            phone="+998901112233",
            region="tashkent_city",
            district="",
            address="",
            delivery_method="pickup",
            comment="",
            lang="uz",
        ),
        None,
    )
    assert second.lead_id == order.lead_id and second.unit_price == 500000
    assert Lead.objects.get(pk=order.lead_id).status == LeadStatus.REPEAT
    assert Order.objects.get(pk=order.pk).amount == 900000  # the first order keeps its snapshot


@pytest.mark.django_db
def test_order_without_price_has_no_amount(variant, visit):
    variant.price = None
    variant.save()
    order = place_order(
        OrderIn(
            variant=variant,
            quantity=3,
            name="A",
            phone="+998901112233",
            region="andijan",
            district="",
            address="",
            delivery_method="post",
            comment="",
            lang="ru",
        ),
        visit,
    )
    assert order.unit_price is None and order.amount is None


# ------------------------------------------------------------------ notifications


@pytest.mark.django_db
def test_notify_manager_logs_without_email_and_throttles_per_phone(variant, settings, caplog):
    settings.MANAGER_EMAIL = ""
    lead = Lead.objects.create(phone="+998901234567", source="landing", language="uz")
    order = Order.objects.create(
        lead=lead,
        variant=variant,
        quantity=1,
        name="A",
        phone="+998901234567",
        region="andijan",
        delivery_method="post",
        lang="uz",
    )
    with caplog.at_level("INFO"):
        assert notify_manager("order", order.pk) == "log"
    assert (
        "MANAGER NOTIFICATION" in caplog.text
        and f"/admin/website/order/{order.pk}/change/" in caplog.text
    )
    assert (
        "+998901234567" not in caplog.text.split("MANAGER NOTIFICATION")[1]
    )  # no PII in the channel
    assert notify_manager("order", order.pk) == "throttled"
    assert notify_manager("lead", lead.pk) == "throttled"  # same phone


@pytest.mark.django_db
def test_notify_manager_sends_email_when_configured(settings):
    settings.MANAGER_EMAIL = "manager@example.com"
    settings.EMAIL_HOST = "smtp.example.com"
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    lead = Lead.objects.create(phone="+998901234567", source="landing", language="uz")
    assert notify_manager("lead", lead.pk) == "email"
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["manager@example.com"]
    assert f"/admin/leads/lead/{lead.pk}/change/" in mail.outbox[0].body


# ------------------------------------------------------------------ content gates


@pytest.mark.django_db
def test_content_gates(admin_user):
    section = ProductSection.objects.create(
        product=Product.main(), key=SectionKey.USAGE, text_ru="По 1 капсуле", source_kb=515
    )
    assert section.approved is False
    section.approve(admin_user)
    assert section.approved and section.approved_by == admin_user
    review = Review.objects.create(name="Malika", text_ru="Спасибо")
    assert Review.objects.filter(verified=True).count() == 0
    review.verify(admin_user)
    assert Review.objects.filter(verified=True).count() == 1
    faq = FAQ.objects.create(question_ru="Q?", answer_ru="A", published_ru=True)
    assert faq.published_in("ru") and not faq.published_in("uz")
    article = Article.objects.create(
        slug="a", category="lifestyle", title_uz="T", published_uz=True, published_ru=True
    )
    assert article.published_in("uz") and not article.published_in("ru")  # no ru title


@pytest.mark.django_db
def test_test_definition_edit_voids_approval(admin_user):
    definition = TestDefinition.objects.create(version=1, yaml_text="version: 1\n")
    assert definition.checksum and definition.approved is False
    definition.approve(admin_user)
    assert TestDefinition.objects.get(pk=definition.pk).approved is True
    definition.yaml_text = "version: 1\nquestions: []\n"
    definition.save()
    fresh = TestDefinition.objects.get(pk=definition.pk)
    assert fresh.approved is False and fresh.approved_by is None
    assert TestDefinition.current() == fresh


# ------------------------------------------------------------------ events


@pytest.mark.django_db
def test_record_events_caps_per_visit(visit):
    n = record_events(visit, [{"event": "page_view", "path": "/", "lang": "uz"}] * 3)
    assert n == 3 and visit.events.count() == 3
    visit.refresh_from_db()
    assert visit.events_count == 3
    visit.events_count = 499
    visit.save()
    assert record_events(visit, [{"event": "page_view"}, {"event": "page_view"}]) == 1
    visit.refresh_from_db()
    assert record_events(visit, [{"event": "page_view"}]) == 0


# ------------------------------------------------------------------ migration


@pytest.mark.django_db
def test_status_migration_maps_phase_3a_values_both_ways():
    module = importlib.import_module("leads.migrations.0003_lead_status_pipeline")
    lead = Lead.objects.create(phone="+998901234567", source="landing", language="uz")
    Lead.objects.filter(pk=lead.pk).update(status="callback")
    module.forward(django_apps, None)
    assert Lead.objects.get(pk=lead.pk).status == "qualified"
    Lead.objects.filter(pk=lead.pk).update(status="delivered")
    module.backward(django_apps, None)
    assert Lead.objects.get(pk=lead.pk).status == "ordered"
    Lead.objects.filter(pk=lead.pk).update(status="closed")
    module.forward(django_apps, None)
    assert Lead.objects.get(pk=lead.pk).status == "closed"


@pytest.mark.django_db
def test_article_body_is_sanitised_on_save():
    from website.html import clean_article_html

    dirty = (
        '<h2 onclick="x()">T</h2><p>ok <a href="javascript:alert(1)">bad</a> '
        '<a href="https://megafertil.uz/x">good</a></p><script>alert(1)</script>'
        '<img src="/media/a.jpg" alt="a" onerror="x()"><iframe src="https://evil"></iframe>'
        "<!-- c --><style>p{}</style>"
    )
    cleaned = clean_article_html(dirty)
    assert "<script" not in cleaned and "<iframe" not in cleaned and "<style" not in cleaned
    assert "onclick" not in cleaned and "onerror" not in cleaned and "javascript:" not in cleaned
    assert 'href="https://megafertil.uz/x"' in cleaned and 'rel="noopener"' in cleaned
    assert '<img src="/media/a.jpg" alt="a">' in cleaned
    assert "<!--" not in cleaned
    a = Article.objects.create(slug="s", category="expert", title_ru="t", body_ru=dirty, body_uz="")
    a.refresh_from_db()
    assert "<script" not in a.body_ru and a.body_uz == ""
