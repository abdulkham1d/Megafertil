"""KB review endpoints of the CRM UI (`/api/ui/kb/*`): filters, search, prev/next
numbers, the four review actions with their permissions and audit trail."""

from __future__ import annotations

import pytest
from django.test import Client

from kb.models import KBEntry, KBReviewEvent, ReviewAction, UzStatus

ENTRIES = "/api/ui/kb/entries"
DRAFT = {"question_uz": "Preparatni qanday saqlash kerak?", "answer_uz": "Quruq joyda."}


def put_json(client: Client, url: str, body: dict):
    return client.put(url, body, content_type="application/json")


# ------------------------------------------------------------------ list / meta


@pytest.mark.django_db
def test_meta_lists_sections_and_counts(consultant_client, kb_entries):
    r = consultant_client.get("/api/ui/kb/meta")
    assert r.status_code == 200
    body = r.json()
    names = [s["name"] for s in body["sections"]]
    assert "Сервис, консультация и маршрутизация к врачу" in names
    assert body["counts"]["total"] == len(kb_entries)
    assert body["counts"]["needs_review"] == 1  # Q65
    assert body["counts"]["approved"] == 0
    assert body["counts"]["uz_draft"] == 0 and body["counts"]["uz_approved"] == 0
    assert body["uz_status"] == ["missing", "draft", "approved"]
    assert body["risk_tiers"] == [1, 2, 3]


@pytest.mark.django_db
def test_list_is_paginated_and_ordered_by_number(consultant_client, kb_entries):
    r = consultant_client.get(ENTRIES, {"page_size": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == len(kb_entries) and body["page"] == 1 and body["page_size"] == 5
    numbers = [item["number"] for item in body["items"]]
    assert numbers == sorted(kb_entries)[:5]
    item = body["items"][0]
    assert set(item) >= {
        "number",
        "section",
        "question_ru",
        "risk_tier",
        "needs_review",
        "approved",
        "uz_status",
        "active",
    }
    page2 = consultant_client.get(ENTRIES, {"page_size": 5, "page": 2}).json()
    assert [i["number"] for i in page2["items"]] == sorted(kb_entries)[5:10]
    assert consultant_client.get(ENTRIES, {"page_size": 5, "page": 99}).json()["items"] == []


@pytest.mark.django_db
def test_list_filters(admin_client, consultant_client, kb_entries):
    def numbers(**params):
        r = consultant_client.get(ENTRIES, params)
        assert r.status_code == 200, r.content
        return [i["number"] for i in r.json()["items"]]

    assert numbers(needs_review="true") == [65]
    assert 65 not in numbers(needs_review="false")
    assert numbers(risk_tier=3) == [65]
    routing = numbers(section="Сервис, консультация и маршрутизация к врачу")
    assert routing and all(kb_entries[n].section.startswith("Сервис") for n in routing)
    assert numbers(q="хранить") == [512]
    assert numbers(q="Q511") == [511] and numbers(q="511") == [511]
    assert numbers(uz_status="draft") == []
    put_json(consultant_client, f"{ENTRIES}/512/uz", DRAFT)
    assert numbers(uz_status="draft") == [512]
    assert 512 not in numbers(uz_status="missing")
    admin_client.post(f"{ENTRIES}/511/approve")
    assert numbers(approved="true") == [511]
    assert 511 not in numbers(approved="false")
    kb_entries[3].active = False
    kb_entries[3].save()
    assert 3 not in numbers(active="true") and numbers(active="false") == [3]
    assert consultant_client.get(ENTRIES, {"risk_tier": 7}).status_code == 422
    assert consultant_client.get(ENTRIES, {"uz_status": "bogus"}).status_code == 422


@pytest.mark.django_db
def test_numbers_follow_the_same_filters(consultant_client, kb_entries):
    r = consultant_client.get(f"{ENTRIES}/numbers")
    assert r.status_code == 200 and r.json() == sorted(kb_entries)
    assert consultant_client.get(f"{ENTRIES}/numbers", {"needs_review": "true"}).json() == [65]
    assert consultant_client.get(f"{ENTRIES}/numbers", {"q": "хранить"}).json() == [512]


# ------------------------------------------------------------------ detail


@pytest.mark.django_db
def test_detail_shows_texts_note_and_permissions(consultant_client, admin_client, kb_entries):
    r = consultant_client.get(f"{ENTRIES}/65")
    assert r.status_code == 200
    body = r.json()
    assert body["number"] == 65 and body["needs_review"] is True
    assert body["review_note"].startswith("Формулировка-гарантия")
    assert body["question_ru"] == kb_entries[65].question_ru
    assert body["answer_ru"] == kb_entries[65].answer_ru
    assert body["question_uz"] == "" and body["uz_status"] == "missing"
    assert body["approved"] is False and body["approved_by"] is None
    assert body["events"] == []
    assert body["can"] == {
        "draft_uz": True,
        "approve_uz": False,
        "approve": False,
        "clear_needs_review": False,
    }
    assert admin_client.get(f"{ENTRIES}/65").json()["can"] == {
        "draft_uz": True,
        "approve_uz": True,
        "approve": True,
        "clear_needs_review": True,
    }
    assert consultant_client.get(f"{ENTRIES}/9999").status_code == 404


# ------------------------------------------------------------------ uz draft


@pytest.mark.django_db
def test_consultant_saves_uz_draft_and_it_is_recorded(
    consultant_client, consultant_user, kb_entries
):
    r = put_json(consultant_client, f"{ENTRIES}/512/uz", DRAFT)
    assert r.status_code == 200, r.content
    body = r.json()
    assert body["uz_status"] == "draft"
    assert body["question_uz"] == DRAFT["question_uz"]
    assert body["answer_uz"] == DRAFT["answer_uz"]
    assert body["events"][0]["action"] == "save_uz_draft"
    assert body["events"][0]["user"] == "consultant"
    assert body["events"][0]["at"]
    entry = KBEntry.objects.get(number=512)
    assert entry.uz_status == UzStatus.DRAFT
    event = KBReviewEvent.objects.get(entry=entry)
    assert event.action == ReviewAction.SAVE_UZ_DRAFT and event.user == consultant_user
    # the Uzbek path still cannot speak a draft
    assert not entry.speakable_in("uz")


@pytest.mark.django_db
def test_uz_draft_validation(consultant_client, kb_entries):
    url = f"{ENTRIES}/512/uz"
    assert put_json(consultant_client, url, {"question_uz": "q"}).status_code == 422
    assert put_json(consultant_client, url, {"question_uz": "q", "answer_uz": 5}).status_code == 422
    assert (
        put_json(consultant_client, url, {"question_uz": "x" * 5001, "answer_uz": "a"}).status_code
        == 422
    )
    assert put_json(consultant_client, f"{ENTRIES}/9999/uz", DRAFT).status_code == 404
    # emptying both texts sends the entry back to "missing"
    put_json(consultant_client, url, DRAFT)
    r = put_json(consultant_client, url, {"question_uz": " ", "answer_uz": ""})
    assert r.status_code == 200 and r.json()["uz_status"] == "missing"


@pytest.mark.django_db
def test_editing_an_approved_uz_text_voids_the_approval(admin_client, kb_entries):
    put_json(admin_client, f"{ENTRIES}/512/uz", DRAFT)
    r = admin_client.post(f"{ENTRIES}/512/approve-uz")
    assert r.status_code == 200 and r.json()["uz_status"] == "approved"
    assert r.json()["uz_approved_by"] == "admin" and r.json()["uz_approved_at"]
    r = put_json(admin_client, f"{ENTRIES}/512/uz", {**DRAFT, "answer_uz": "Salqin joyda."})
    assert r.status_code == 200
    assert r.json()["uz_status"] == "draft" and r.json()["uz_approved_by"] is None
    entry = KBEntry.objects.get(number=512)
    assert entry.uz_approved_at is None and not entry.speakable_in("uz")


# ------------------------------------------------------------------ approvals


@pytest.mark.django_db
def test_approve_uz_is_admin_only_and_needs_text(consultant_client, admin_client, kb_entries):
    assert consultant_client.post(f"{ENTRIES}/512/approve-uz").status_code == 403
    assert admin_client.post(f"{ENTRIES}/512/approve-uz").status_code == 409  # no text
    put_json(consultant_client, f"{ENTRIES}/512/uz", DRAFT)
    assert consultant_client.post(f"{ENTRIES}/512/approve-uz").status_code == 403
    r = admin_client.post(f"{ENTRIES}/512/approve-uz")
    assert r.status_code == 200 and r.json()["uz_status"] == "approved"
    entry = KBEntry.objects.get(number=512)
    assert entry.speakable_in("uz")
    actions = list(entry.review_events.values_list("action", flat=True))
    assert actions == ["approve_uz", "save_uz_draft"]  # newest first
    assert admin_client.post(f"{ENTRIES}/9999/approve-uz").status_code == 404


@pytest.mark.django_db
def test_approve_ru_is_admin_only_and_clears_the_flag(
    consultant_client, admin_client, admin_user, kb_entries
):
    assert consultant_client.post(f"{ENTRIES}/65/approve").status_code == 403
    r = admin_client.post(f"{ENTRIES}/65/approve")
    assert r.status_code == 200
    body = r.json()
    assert body["approved"] is True and body["approved_by"] == "admin" and body["approved_at"]
    assert body["needs_review"] is False
    entry = KBEntry.objects.get(number=65)
    assert entry.approved_by == admin_user and entry.speakable
    assert entry.review_events.get().action == ReviewAction.APPROVE_RU
    # an unflagged entry can be signed off too
    r = admin_client.post(f"{ENTRIES}/3/approve")
    assert r.status_code == 200 and r.json()["approved"] is True


@pytest.mark.django_db
def test_clear_needs_review_is_admin_only_and_keeps_approval_empty(
    consultant_client, admin_client, kb_entries
):
    assert consultant_client.post(f"{ENTRIES}/65/clear-review").status_code == 403
    r = admin_client.post(f"{ENTRIES}/65/clear-review")
    assert r.status_code == 200
    body = r.json()
    assert body["needs_review"] is False and body["approved"] is False
    assert body["review_note"]  # the note stays for the record
    assert body["events"][0]["action"] == "clear_needs_review"
    entry = KBEntry.objects.get(number=65)
    assert entry.speakable and entry.approved_at is None
    assert admin_client.post(f"{ENTRIES}/3/clear-review").status_code == 409  # not flagged


@pytest.mark.django_db
def test_admin_actions_share_the_audit_trail(admin_client, admin_user, kb_entries):
    """The Django admin actions call the same model methods, so they are audited too."""
    entry = kb_entries[65]
    entry.approve(admin_user)
    assert KBReviewEvent.objects.filter(entry=entry, action="approve_ru").count() == 1
    body = admin_client.get(f"{ENTRIES}/65").json()
    assert body["events"][0] == {
        "action": "approve_ru",
        "user": "admin",
        "at": body["events"][0]["at"],
    }
