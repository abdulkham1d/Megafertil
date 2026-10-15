"""Roles in the admin: a consultant cannot approve a KB entry or manage users; the admin
can; admin pages render in Russian."""

from __future__ import annotations

import pytest
from django.urls import reverse


@pytest.fixture
def review_entry(kb_entries):
    entry = kb_entries[65]
    assert entry.needs_review
    return entry


@pytest.mark.django_db
def test_consultant_cannot_approve_kb_entry(consultant_client, review_entry):
    url = reverse("admin:kb_kbentry_changelist")
    r = consultant_client.post(
        url, {"action": "approve", "_selected_action": [review_entry.pk]}, follow=True
    )
    assert r.status_code == 200
    review_entry.refresh_from_db()
    assert review_entry.needs_review and review_entry.approved_by is None
    # the action is not even offered
    page = consultant_client.get(url).content.decode()
    assert 'value="approve"' not in page


@pytest.mark.django_db
def test_admin_can_approve_kb_entry(admin_client, admin_user, review_entry):
    url = reverse("admin:kb_kbentry_changelist")
    admin_client.post(url, {"action": "approve", "_selected_action": [review_entry.pk]})
    review_entry.refresh_from_db()
    assert not review_entry.needs_review
    assert review_entry.approved_by == admin_user and review_entry.approved_at is not None
    assert review_entry.speakable


@pytest.mark.django_db
def test_consultant_has_no_user_management(consultant_client):
    assert consultant_client.get(reverse("admin:auth_user_changelist")).status_code == 403
    index = consultant_client.get(reverse("admin:index")).content.decode()
    assert "auth/user" not in index


@pytest.mark.django_db
def test_kb_changelist_defaults_to_needs_review(admin_client, kb_entries):
    r = admin_client.get(reverse("admin:kb_kbentry_changelist"))
    page = r.content.decode()
    assert "Q65" in page or "65" in page
    assert r.context["cl"].result_count == 1  # only the needs_review entry by default
    r_all = admin_client.get(reverse("admin:kb_kbentry_changelist") + "?needs_review=all")
    assert r_all.context["cl"].result_count == len(kb_entries)


@pytest.mark.django_db
def test_lead_changelist_has_status_filter(admin_client):
    r = admin_client.get(reverse("admin:leads_lead_changelist"))
    assert r.status_code == 200
    titles = [f.title for f in r.context["cl"].filter_specs]
    assert any(str(t) == "статус" for t in titles)


@pytest.mark.django_db
def test_admin_is_in_russian(admin_client):
    page = admin_client.get(reverse("admin:index")).content.decode()
    assert 'lang="ru"' in page and "База знаний" in page and "Заказы" in page
