"""The acceptance criterion from Phase 3a: a consultant can resolve an escalation but
cannot approve a KB entry; admin pages render in Russian; the call page shows the
player and the transcript."""

from __future__ import annotations

import pytest
from django.urls import reverse
from django.utils import timezone

from calls.models import Turn
from calls.services import RecordingUpload, finish_call
from core.choices import CallOutcome, DialogueState
from escalations.models import Escalation, EscalationReason


@pytest.fixture
def escalation(call):
    return Escalation.objects.create(
        call=call, reason=EscalationReason.HARD_STOP, callback_phone="+998901234567"
    )


@pytest.fixture
def review_entry(kb_entries):
    entry = kb_entries[65]
    assert entry.needs_review
    return entry


@pytest.mark.django_db
def test_consultant_can_resolve_escalation(consultant_client, consultant_user, escalation):
    url = reverse("admin:escalations_escalation_changelist")
    r = consultant_client.post(
        url, {"action": "mark_resolved", "_selected_action": [escalation.pk]}, follow=True
    )
    assert r.status_code == 200
    escalation.refresh_from_db()
    assert escalation.resolved and escalation.resolved_at is not None
    assert escalation.assigned_to == consultant_user


@pytest.mark.django_db
def test_consultant_can_assign_escalation(consultant_client, consultant_user, escalation):
    url = reverse("admin:escalations_escalation_changelist")
    consultant_client.post(url, {"action": "assign_to_me", "_selected_action": [escalation.pk]})
    escalation.refresh_from_db()
    assert escalation.assigned_to == consultant_user and not escalation.resolved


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
    assert consultant_client.get(reverse("admin:core_servicetoken_changelist")).status_code == 403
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
def test_escalation_changelist_defaults_to_open(admin_client, escalation, call):
    resolved = Escalation.objects.create(
        call=call, reason=EscalationReason.OTHER, callback_phone="+998901234567", resolved=True
    )
    r = admin_client.get(reverse("admin:escalations_escalation_changelist"))
    ids = {obj.pk for obj in r.context["cl"].result_list}
    assert ids == {escalation.pk}
    r = admin_client.get(reverse("admin:escalations_escalation_changelist") + "?resolved=yes")
    assert {obj.pk for obj in r.context["cl"].result_list} == {resolved.pk}


@pytest.mark.django_db
def test_lead_changelist_has_status_filter(admin_client):
    r = admin_client.get(reverse("admin:leads_lead_changelist"))
    assert r.status_code == 200
    titles = [f.title for f in r.context["cl"].filter_specs]
    assert any(str(t) == "статус" for t in titles)


@pytest.mark.django_db
def test_admin_is_in_russian(admin_client):
    page = admin_client.get(reverse("admin:index")).content.decode()
    assert 'lang="ru"' in page and "Эскалации" in page and "База знаний" in page


@pytest.mark.django_db
def test_call_page_shows_player_and_transcript(admin_client, call, kb_entries, local_recordings):
    now = timezone.now()
    Turn.objects.create(
        call=call, idx=0, speaker="agent", text="Здравствуйте", lang="ru", state="GREETING", ts=now
    )
    Turn.objects.create(
        call=call,
        idx=1,
        speaker="agent",
        text="Ответ из базы",
        lang="ru",
        state="QA",
        kb_entry=kb_entries[511],
        retrieval_score=0.91,
        latency_ms=640,
        ts=now,
    )
    finish_call(
        call,
        outcome=CallOutcome.RECOMMEND_PRODUCT,
        final_state=DialogueState.CLOSE,
        recording=RecordingUpload(b"RIFF" + b"\0" * 40),
    )
    r = admin_client.get(reverse("admin:calls_call_change", args=[call.pk]))
    page = r.content.decode()
    assert "<audio" in page and reverse("calls:recording", args=[call.pk]) in page
    assert 'id="transcript"' in page and "Ответ из базы" in page and "Q511" in page
    assert "0,91" in page and "640" in page and "Транскрипт" in page  # ru locale: decimal comma


@pytest.mark.django_db
def test_call_page_without_recording(admin_client, call):
    r = admin_client.get(reverse("admin:calls_call_change", args=[call.pk]))
    page = r.content.decode()
    assert "<audio" not in page and "нет записи" in page
