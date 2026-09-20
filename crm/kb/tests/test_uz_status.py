"""Phase 2a: `uz_status` gates the Uzbek path — only approved Uzbek texts are speakable,
searchable or counted; the approve action is admin-only; ingest never touches it."""

from __future__ import annotations

import pytest
from django.urls import reverse

from kb.models import KBEntry, UzStatus

UZ_Q = "Bir qadoq necha kunga yetadi?"
UZ_A = "Bir qadoq 180 kapsula, 30 kunga."


@pytest.fixture
def uz_entries(kb_entries):
    """Q511 gets a draft Uzbek text, Q512 an approved one, Q3 stays missing."""
    draft = kb_entries[511]
    draft.question_uz, draft.answer_uz, draft.uz_status = UZ_Q, UZ_A, UzStatus.DRAFT
    draft.save()
    approved = kb_entries[512]
    approved.question_uz = "Preparatni qanday saqlash kerak?"
    approved.answer_uz = "Quruq joyda."
    approved.uz_status = UzStatus.APPROVED
    approved.save()
    return kb_entries


@pytest.mark.django_db
def test_default_status_is_missing_and_ru_speakable_is_unchanged(kb_entries):
    entry = kb_entries[511]
    assert entry.uz_status == UzStatus.MISSING
    assert entry.speakable_in("ru") and not entry.speakable_in("uz")


@pytest.mark.django_db
def test_only_approved_uzbek_text_is_speakable(uz_entries):
    assert not uz_entries[511].speakable_in("uz")  # draft
    assert uz_entries[512].speakable_in("uz")  # approved
    assert not uz_entries[3].speakable_in("uz")  # missing
    flagged = uz_entries[65]  # needs_review beats uz_status
    flagged.question_uz, flagged.answer_uz, flagged.uz_status = "q", "a", UzStatus.APPROVED
    assert not flagged.speakable_in("uz") and not flagged.speakable_in("ru")


@pytest.mark.django_db
def test_approve_uz_refuses_entries_without_uzbek_text(admin_user, uz_entries):
    empty = uz_entries[3]
    assert empty.approve_uz(admin_user) is False
    empty.refresh_from_db()
    assert empty.uz_status == UzStatus.MISSING and empty.uz_approved_by is None
    draft = uz_entries[511]
    assert draft.approve_uz(admin_user) is True
    draft.refresh_from_db()
    assert draft.uz_status == UzStatus.APPROVED and draft.uz_approved_by == admin_user
    assert draft.uz_approved_at is not None and draft.speakable_in("uz")


@pytest.mark.django_db
def test_admin_action_approves_uz_and_consultant_cannot(
    admin_client, admin_user, consultant_client, uz_entries
):
    # the changelist opens on "awaiting review"; the Uzbek drafts live in the full list
    url = reverse("admin:kb_kbentry_changelist") + "?needs_review=all"
    draft = uz_entries[511]
    r = consultant_client.post(
        url, {"action": "approve_uz", "_selected_action": [draft.pk]}, follow=True
    )
    assert r.status_code == 200
    draft.refresh_from_db()
    assert draft.uz_status == UzStatus.DRAFT
    assert 'value="approve_uz"' not in consultant_client.get(url).content.decode()

    r = admin_client.post(
        url,
        {"action": "approve_uz", "_selected_action": [draft.pk, uz_entries[3].pk]},
        follow=True,
    )
    assert r.status_code == 200
    draft.refresh_from_db()
    assert draft.uz_status == UzStatus.APPROVED and draft.uz_approved_by == admin_user
    assert uz_entries[3].__class__.objects.get(pk=uz_entries[3].pk).uz_status == UzStatus.MISSING
    page = r.content.decode()
    assert "Утверждено узбекских текстов: 1" in page and "пропущено (нет текста): 1" in page


@pytest.mark.django_db
def test_admin_filter_by_uz_status(admin_client, uz_entries):
    url = reverse("admin:kb_kbentry_changelist")
    row = {
        n: f'href="{reverse("admin:kb_kbentry_change", args=[uz_entries[n].pk])}'
        for n in (511, 512)
    }
    page = admin_client.get(url + "?needs_review=all&uz_status=approved").content.decode()
    assert row[512] in page and row[511] not in page
    page = admin_client.get(url + "?needs_review=all&uz_status=draft").content.decode()
    assert row[511] in page and row[512] not in page


@pytest.mark.django_db
def test_status_endpoint_counts_only_approved_uzbek(api_client, uz_entries):
    r = api_client.get("/api/kb/status")
    assert r.status_code == 200
    assert r.json()["languages"]["uz"] == 1  # Q512 approved; Q511 draft is not counted
    r = api_client.get("/api/kb/entries/511")
    assert r.json()["uz_status"] == "draft" and r.json()["answer_uz"] == UZ_A


@pytest.mark.django_db
def test_search_in_uzbek_ignores_drafts(uz_entries, monkeypatch):
    """The search path filters uz_status=approved before ranking (checked on the
    lexeme index, which is the part that runs on SQLite)."""
    from kb import retrieval

    seen: dict = {}

    def fake_lexeme_index(lang, include_review=False):
        seen["lang"] = lang
        return retrieval.LexemeIndex({uz_entries[512].id: frozenset({"saqlash"})})

    monkeypatch.setattr(retrieval, "lexeme_index", fake_lexeme_index)
    monkeypatch.setattr(retrieval, "query_lexemes", lambda q, lang: frozenset({"saqlash"}))
    monkeypatch.setattr(retrieval, "vector_candidates", lambda *a, **k: {})
    hits = retrieval.search("qanday saqlash", "uz", 3, embedder=lambda q: [0.0] * 1024)
    assert [h.number for h in hits] == [512] and hits[0].uz_status == "approved"
    assert seen["lang"] == "uz"
    assert hits[0].question == "Preparatni qanday saqlash kerak?"
    assert hits[0].answer == "Quruq joyda."


@pytest.mark.django_db
def test_ingest_never_touches_uz_status(uz_entries, monkeypatch, tmp_path):
    """Re-ingesting the PDF updates the Russian columns only (no machine translation)."""
    from django.conf import settings

    pdf = settings.BASE_DIR.parent / "kb" / "source" / "Мега_фертил_624.pdf"
    if not pdf.exists():
        pytest.skip("client PDF not present")
    from django.core.management import call_command

    call_command(
        "ingest_kb", report=tmp_path / "r.md", entries_json=tmp_path / "e.json", verbosity=0
    )
    assert KBEntry.objects.get(number=511).uz_status == UzStatus.DRAFT
    assert KBEntry.objects.get(number=512).uz_status == UzStatus.APPROVED
    assert KBEntry.objects.get(number=511).answer_uz == UZ_A
