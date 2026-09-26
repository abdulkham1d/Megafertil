"""Administrator action log (TZ §21, B7): Django's LogEntry shown read-only to the admin
role; every custom admin action, every CRM UI review action and every login or logout
writes one row; phone numbers never land in the log."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from django.contrib.admin.models import ADDITION, CHANGE, LogEntry
from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import translation

from core import audit
from escalations.models import Escalation, EscalationReason
from kb.models import KBEntry
from leads.models import Lead
from website.models import (
    BlockKind,
    Order,
    Product,
    ProductBlock,
    ProductSection,
    ProductVariant,
    Review,
    SectionKey,
    TestDefinition,
)

User = get_user_model()

LOG_LIST = "admin:admin_logentry_changelist"
LOG_CHANGE = "admin:admin_logentry_change"
PHONES = ("+998901234567", "+998712000000", "+998935550011")
PHONE_RE = re.compile(r"\+?998[\s\-]?\d{2}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}")
ENTRIES = "/api/ui/kb/entries"


def entries_for(model, message: str) -> list[LogEntry]:
    content_type = ContentType.objects.get_for_model(model)
    return list(LogEntry.objects.filter(content_type=content_type, change_message=message))


def assert_no_phone_in_log() -> None:
    for entry in LogEntry.objects.all():
        for text in (entry.change_message, entry.object_repr):
            assert not PHONE_RE.search(text), text
            assert not any(phone in text for phone in PHONES), text


# ------------------------------------------------------------------ the log page


@pytest.fixture
def log_entry(admin_user) -> LogEntry:
    return audit.log_action(admin_user, admin_user, audit.LOGIN)


@pytest.mark.django_db
def test_admin_sees_the_log_and_the_consultant_does_not(admin_client, consultant_client, log_entry):
    assert admin_client.get(reverse(LOG_LIST)).status_code == 200
    assert consultant_client.get(reverse(LOG_LIST)).status_code == 403
    change = reverse(LOG_CHANGE, args=[log_entry.pk])
    assert consultant_client.get(change).status_code == 403
    assert "admin/logentry" not in consultant_client.get(reverse("admin:index")).content.decode()
    assert "admin/logentry" in admin_client.get(reverse("admin:index")).content.decode()


@pytest.mark.django_db
def test_admin_group_member_without_superuser_sees_the_log(roles, log_entry):
    user = User.objects.create_user("manager", is_staff=True)
    user.groups.add(roles["admin"])
    client = Client()
    client.force_login(user)
    assert client.get(reverse(LOG_LIST)).status_code == 200


@pytest.mark.django_db
def test_the_log_is_read_only_for_everyone(admin_client, admin_user, log_entry):
    model_admin = site._registry[LogEntry]
    request = RequestFactory().get("/")
    request.user = admin_user  # a superuser: the strongest case
    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request, log_entry)
    assert not model_admin.has_delete_permission(request, log_entry)
    r = admin_client.get(reverse(LOG_CHANGE, args=[log_entry.pk]))
    assert r.status_code == 200
    page = r.content.decode()
    assert "admin" in page and 'name="_save"' not in page and 'name="_continue"' not in page
    assert "deletelink" not in page
    assert admin_client.get(reverse("admin:admin_logentry_add")).status_code == 403
    r = admin_client.post(reverse(LOG_CHANGE, args=[log_entry.pk]), {"change_message": "x"})
    assert r.status_code == 403
    delete = reverse("admin:admin_logentry_delete", args=[log_entry.pk])
    assert admin_client.post(delete, {"post": "yes"}).status_code == 403
    assert LogEntry.objects.filter(pk=log_entry.pk, change_message=audit.LOGIN).exists()
    listing = admin_client.get(reverse(LOG_LIST)).content.decode()
    assert 'value="delete_selected"' not in listing


@pytest.mark.django_db
def test_a_user_with_log_rows_is_deactivated_not_deleted(admin_client, consultant_user):
    """Deliberate (DECISIONS 2026-09-26): the log cannot be deleted, so Django refuses to
    delete a user who owns log rows (every login writes one). The audit trail survives;
    an account that must go is deactivated instead."""
    Client().force_login(consultant_user)  # the login writes the consultant's first row
    assert LogEntry.objects.filter(user=consultant_user).exists()
    delete = reverse("admin:auth_user_delete", args=[consultant_user.pk])
    assert admin_client.post(delete, {"post": "yes"}).status_code == 403
    assert User.objects.filter(pk=consultant_user.pk).exists()
    consultant_user.is_active = False
    consultant_user.save(update_fields=["is_active"])
    assert not Client().login(username="consultant", password="unused")
    assert LogEntry.objects.filter(user=consultant_user).exists()


@pytest.mark.django_db
def test_recent_actions_on_the_index_leave_out_logins(admin_client, admin_user, kb_entries):
    entry = kb_entries[65]
    audit.log_action(admin_user, entry, "approve_ru")
    assert LogEntry.objects.filter(user=admin_user, change_message=audit.LOGIN).exists()
    index = admin_client.get(reverse("admin:index")).content.decode()
    recent = index.split('id="recent-actions-module"', 1)[1]
    assert reverse("admin:kb_kbentry_change", args=[entry.pk]) in recent
    assert reverse("admin:auth_user_change", args=[admin_user.pk]) not in recent


@pytest.mark.django_db
def test_the_log_page_masks_phones_and_labels_the_codes(admin_client, admin_user):
    escalations = ContentType.objects.get_for_model(Escalation)
    # a row Django's own change form would write: its repr carries the callback phone
    LogEntry.objects.create(
        user=admin_user,
        content_type=escalations,
        object_id="1",
        object_repr="Hard-stop condition — +998901234567",
        action_flag=CHANGE,
        change_message="[]",
    )
    audit.log_action(admin_user, admin_user, audit.LOGIN)
    page = admin_client.get(reverse(LOG_LIST)).content.decode()
    assert "+998901234567" not in page and audit.MASK in page
    assert str(audit.MESSAGE_LABELS[audit.LOGIN]) in page


# ------------------------------------------------------------------ the helper


@pytest.mark.django_db
def test_log_action_writes_one_row_against_the_object(admin_user, kb_entries):
    entry = kb_entries[65]
    row = audit.log_action(admin_user, entry, "approve_ru")
    assert row is not None and row.pk
    assert row.user == admin_user and row.action_flag == CHANGE
    assert row.content_type == ContentType.objects.get_for_model(KBEntry)
    assert row.object_id == str(entry.pk) and row.object_repr == "Q65"
    assert row.change_message == "approve_ru"
    added = audit.log_action(admin_user, entry, "created", ADDITION)
    assert added.action_flag == ADDITION


@pytest.mark.django_db
def test_log_action_skips_anonymous_users(kb_entries):
    from django.contrib.auth.models import AnonymousUser

    assert audit.log_action(None, kb_entries[65], "x") is None
    assert audit.log_action(AnonymousUser(), kb_entries[65], "x") is None
    assert not LogEntry.objects.exists()


@pytest.mark.django_db
def test_log_action_refuses_an_unknown_flag(admin_user):
    with pytest.raises(ValueError):
        audit.log_action(admin_user, admin_user, "x", flag=9)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("#12 +998901234567 MF-180×1", f"#12 {audit.MASK} MF-180×1"),
        ("Hard-stop — +998 90 123-45-67", f"Hard-stop — {audit.MASK}"),
        ("call 90 123 45 67 back", f"call {audit.MASK} back"),
        ("Q65", "Q65"),
        ("MF-180 (180)", "MF-180 (180)"),
        ("v2 approved", "v2 approved"),
    ],
)
def test_mask_phones(text, expected):
    assert audit.mask_phones(text) == expected


def test_every_message_code_has_a_label():
    for code in (audit.LOGIN, audit.LOGOUT):
        assert code in audit.MESSAGE_LABELS
    assert audit.message_label("unknown code") is None


@pytest.mark.django_db
def test_describe_capitalises_the_shared_lowercase_kb_labels(admin_user, kb_entries):
    # kb.ReviewAction's Russian labels are lowercase (they follow a name on the entry page)
    row = audit.log_action(admin_user, kb_entries[65], "approve_ru")
    with translation.override("ru"):
        assert audit.describe(row) == "Русский текст утверждён"
    django_row = LogEntry(change_message='[{"added": {}}]')
    with translation.override("ru"):
        assert audit.describe(django_row) == "Добавлено."


# ------------------------------------------------------------------ logins


@pytest.fixture
def admin_with_password(admin_user):
    admin_user.set_password("pw-admin")
    admin_user.save()
    return admin_user


def login_rows(user) -> list[LogEntry]:
    return list(
        LogEntry.objects.filter(
            user=user,
            content_type=ContentType.objects.get_for_model(User),
            object_id=str(user.pk),
            change_message=audit.LOGIN,
        )
    )


@pytest.mark.django_db
def test_admin_login_form_logs_a_login(admin_with_password):
    client = Client()
    client.force_login(admin_with_password)
    assert len(login_rows(admin_with_password)) == 1
    client.logout()
    r = client.post(
        reverse("admin:login"),
        {"username": "admin", "password": "pw-admin", "next": "/admin/"},
    )
    assert r.status_code == 302
    rows = login_rows(admin_with_password)
    assert len(rows) == 2
    assert all(row.action_flag == CHANGE and row.change_message == "login" for row in rows)
    assert all(row.object_repr == "admin" for row in rows)  # no password, no IP


@pytest.mark.django_db
def test_admin_logout_is_logged_and_a_failed_login_is_not(admin_with_password):
    client = Client()
    client.post(reverse("admin:login"), {"username": "admin", "password": "wrong"})
    assert not LogEntry.objects.exists()
    client.post(reverse("admin:login"), {"username": "admin", "password": "pw-admin"})
    client.post(reverse("admin:logout"))
    rows = LogEntry.objects.filter(user=admin_with_password).order_by("pk")
    assert [row.change_message for row in rows] == [audit.LOGIN, audit.LOGOUT]
    # an anonymous logout has no user to log against
    Client().post(reverse("admin:logout"))
    assert LogEntry.objects.count() == 2


@pytest.mark.django_db
def test_crm_ui_login_and_logout_are_logged(consultant_user):
    consultant_user.set_password("pw-consultant")
    consultant_user.save()
    client = Client()
    r = client.post(
        "/api/ui/auth/login",
        {"username": "consultant", "password": "pw-consultant"},
        content_type="application/json",
    )
    assert r.status_code == 200
    assert client.post("/api/ui/auth/logout").status_code == 204
    rows = LogEntry.objects.filter(user=consultant_user).order_by("pk")
    assert [row.change_message for row in rows] == [audit.LOGIN, audit.LOGOUT]
    assert all(str(row.object_id) == str(consultant_user.pk) for row in rows)


# ------------------------------------------------------------------ custom admin actions


def _review_entries(kb_entries) -> list[KBEntry]:
    picked = [kb_entries[n] for n in sorted(kb_entries)[:2]]
    for entry in picked:
        entry.needs_review = True
        entry.question_uz = "Savol"
        entry.answer_uz = "Javob"
        entry.save()
    return picked


def _escalations(call) -> list[Escalation]:
    return [
        Escalation.objects.create(call=call, reason=EscalationReason.HARD_STOP, callback_phone=p)
        for p in ("+998901234567", "+998935550011")
    ]


def _leads() -> list[Lead]:
    return [
        Lead.objects.create(phone=p, source="landing", language="uz")
        for p in ("+998901234567", "+998935550011")
    ]


def _orders() -> list[Order]:
    variant = ProductVariant.objects.create(
        product=Product.main(), sku="MF-180", title_uz="180", title_ru="180", capsules=180
    )
    orders = []
    for phone in ("+998901234567", "+998935550011"):
        lead = Lead.objects.create(phone=phone, source="landing", language="uz")
        orders.append(
            Order.objects.create(
                lead=lead,
                variant=variant,
                quantity=1,
                name="A",
                phone=phone,
                region="andijan",
                delivery_method="post",
                lang="uz",
            )
        )
    return orders


def _reviews() -> list[Review]:
    return [Review.objects.create(name=n, text_ru="Спасибо", rating=5) for n in ("A", "B")]


def _sections() -> list[ProductSection]:
    return [
        ProductSection.objects.create(product=Product.main(), key=key, text_ru="x")
        for key in list(SectionKey)[:2]
    ]


def _blocks() -> list[ProductBlock]:
    return [
        ProductBlock.objects.create(
            product=Product.main(), kind=BlockKind.MECHANISM, slug=slug, text_ru="x"
        )
        for slug in ("one", "two")
    ]


def _definitions() -> list[TestDefinition]:
    return [TestDefinition.objects.create(version=v, yaml_text=f"version: {v}\n") for v in (1, 2)]


@dataclass(frozen=True)
class ActionCase:
    url: str
    action: str
    message: str
    who: str
    make: Callable
    query: str = ""


ACTION_CASES = [
    ActionCase("admin:kb_kbentry_changelist", "approve", "approve_ru", "admin", _review_entries),
    ActionCase("admin:kb_kbentry_changelist", "approve_uz", "approve_uz", "admin", _review_entries),
    ActionCase(
        "admin:escalations_escalation_changelist",
        "assign_to_me",
        "assign_to_me",
        "consultant",
        _escalations,
    ),
    ActionCase(
        "admin:escalations_escalation_changelist",
        "mark_resolved",
        "mark_resolved",
        "consultant",
        _escalations,
    ),
    ActionCase(
        "admin:website_review_changelist", "verify", "verify", "admin", _reviews, "?verified=all"
    ),
    ActionCase("admin:website_productsection_changelist", "approve", "approve", "admin", _sections),
    ActionCase("admin:website_productblock_changelist", "approve", "approve", "admin", _blocks),
    ActionCase(
        "admin:website_testdefinition_changelist", "approve", "approve", "admin", _definitions
    ),
    ActionCase("admin:leads_lead_changelist", "assign_to_me", "assign_to_me", "consultant", _leads),
    *[
        ActionCase("admin:website_order_changelist", name, name, "consultant", _orders)
        for name in ("mark_confirmed", "mark_paid", "mark_delivered")
    ],
]


@pytest.mark.django_db
@pytest.mark.parametrize("case", ACTION_CASES, ids=lambda c: f"{c.url.split(':')[1]}-{c.action}")
def test_each_custom_admin_action_logs_one_row_per_object(request, case, kb_entries, call):
    client = request.getfixturevalue(f"{case.who}_client")
    actor = request.getfixturevalue(f"{case.who}_user")
    if case.make is _review_entries:
        objects = case.make(kb_entries)
    elif case.make is _escalations:
        objects = case.make(call)
    else:
        objects = case.make()
    model = type(objects[0])
    login_rows_before = LogEntry.objects.exclude(content_type__model=model._meta.model_name).count()
    r = client.post(
        reverse(case.url) + case.query,
        {"action": case.action, "_selected_action": [o.pk for o in objects]},
        follow=True,
    )
    assert r.status_code == 200
    rows = entries_for(model, case.message)
    assert sorted(row.object_id for row in rows) == sorted(str(o.pk) for o in objects)
    assert all(row.user == actor and row.action_flag == CHANGE for row in rows)
    assert audit.message_label(case.message) is not None  # the log page shows it in Russian
    # nothing else was logged for these objects, nor elsewhere
    assert LogEntry.objects.filter(
        content_type=ContentType.objects.get_for_model(model)
    ).count() == len(objects)
    assert (
        LogEntry.objects.exclude(content_type__model=model._meta.model_name).count()
        == login_rows_before
    )
    assert_no_phone_in_log()


@pytest.mark.django_db
def test_an_action_that_changes_nothing_logs_nothing(admin_client, kb_entries):
    entry = kb_entries[65]
    entry.approve(None)  # already approved: the action skips it
    admin_client.post(
        reverse("admin:kb_kbentry_changelist") + "?needs_review=all",
        {"action": "approve", "_selected_action": [entry.pk]},
    )
    assert entries_for(KBEntry, "approve_ru") == []


# ------------------------------------------------------------------ CRM UI review actions


@pytest.mark.django_db
def test_crm_ui_review_actions_are_mirrored_to_the_log(
    admin_client, admin_user, consultant_client, consultant_user, kb_entries
):
    r = consultant_client.put(
        f"{ENTRIES}/65/uz",
        {"question_uz": "Savol", "answer_uz": "Javob"},
        content_type="application/json",
    )
    assert r.status_code == 200
    assert admin_client.post(f"{ENTRIES}/65/approve-uz").status_code == 200
    assert admin_client.post(f"{ENTRIES}/65/clear-review").status_code == 200
    assert admin_client.post(f"{ENTRIES}/65/approve").status_code == 200
    rows = LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(KBEntry))
    got = [(row.user_id, row.change_message) for row in rows.order_by("pk")]
    assert got == [
        (consultant_user.pk, "save_uz_draft"),
        (admin_user.pk, "approve_uz"),
        (admin_user.pk, "clear_needs_review"),
        (admin_user.pk, "approve_ru"),
    ]
    assert {row.object_id for row in rows} == {str(kb_entries[65].pk)}
    for _user, code in got:
        assert audit.message_label(code) is not None


@pytest.mark.django_db
def test_refused_crm_ui_actions_log_nothing(admin_client, consultant_client, kb_entries):
    assert consultant_client.post(f"{ENTRIES}/65/approve").status_code == 403
    assert admin_client.post(f"{ENTRIES}/512/approve-uz").status_code == 409  # no Uzbek text
    unflagged = next(n for n, e in sorted(kb_entries.items()) if not e.needs_review)
    assert admin_client.post(f"{ENTRIES}/{unflagged}/clear-review").status_code == 409
    assert not LogEntry.objects.filter(
        content_type=ContentType.objects.get_for_model(KBEntry)
    ).exists()
