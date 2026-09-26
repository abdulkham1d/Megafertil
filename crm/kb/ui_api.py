"""`/api/ui/kb/*` — the KB review screen: filtered list, prev/next numbers, the entry
page and the four review actions. Session auth (core.ui_auth); every action checks
its Django permission, records a `KBReviewEvent` through the model methods (the
entry's own trail, shown in the UI) and a LogEntry (the administrator action log,
TZ §21, core.audit) with the same action code."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from django.db.models import Count, Min, Q, QuerySet
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Query, Router, Schema
from ninja.errors import HttpError
from pydantic import Field

from core.audit import log_action
from core.pagination import PageParams, paginate
from core.ui_auth import require_perm
from kb.models import KBEntry, ReviewAction, RiskTier, UzStatus

router = Router(tags=["ui-kb"])

PERM_VIEW = "kb.view_kbentry"
PERM_DRAFT_UZ = "kb.draft_uz_kbentry"
PERM_APPROVE_UZ = "kb.approve_uz_kbentry"
PERM_APPROVE = "kb.approve_kbentry"

UzStatusName = Literal["missing", "draft", "approved"]
assert set(UzStatusName.__args__) == set(UzStatus.values)

_NUMBER_QUERY = re.compile(r"^\s*[QqКк]?\s*(\d{1,4})\s*$")
MAX_TEXT = 5000


# ------------------------------------------------------------------ schemas


class EntryFilters(Schema):
    section: str | None = None
    risk_tier: int | None = Field(default=None, ge=1, le=3)
    needs_review: bool | None = None
    approved: bool | None = None
    uz_status: UzStatusName | None = None
    active: bool | None = None
    q: str | None = Field(default=None, max_length=200)


class EntryListItem(Schema):
    number: int
    section: str
    question_ru: str
    risk_tier: int
    needs_review: bool
    approved: bool
    uz_status: str
    active: bool


class EntryPage(Schema):
    items: list[EntryListItem]
    total: int
    page: int
    page_size: int


class ReviewEventOut(Schema):
    action: str
    user: str | None
    at: datetime


class EntryCan(Schema):
    draft_uz: bool
    approve_uz: bool
    approve: bool
    clear_needs_review: bool


class EntryDetail(Schema):
    id: int
    number: int
    section: str
    question_ru: str
    answer_ru: str
    question_uz: str
    answer_uz: str
    risk_tier: int
    needs_review: bool
    review_note: str
    approved: bool
    approved_by: str | None
    approved_at: datetime | None
    active: bool
    uz_status: str
    uz_approved_by: str | None
    uz_approved_at: datetime | None
    events: list[ReviewEventOut]
    can: EntryCan


class UzDraftIn(Schema):
    question_uz: str = Field(max_length=MAX_TEXT)
    answer_uz: str = Field(max_length=MAX_TEXT)


class SectionOut(Schema):
    name: str
    count: int


class MetaOut(Schema):
    sections: list[SectionOut]
    counts: dict[str, int]
    risk_tiers: list[int]
    uz_status: list[str]


# ------------------------------------------------------------------ helpers


def apply_filters(queryset: QuerySet, f: EntryFilters) -> QuerySet:
    if f.section:
        queryset = queryset.filter(section=f.section)
    if f.risk_tier is not None:
        queryset = queryset.filter(risk_tier=f.risk_tier)
    if f.needs_review is not None:
        queryset = queryset.filter(needs_review=f.needs_review)
    if f.approved is not None:
        queryset = queryset.filter(approved_at__isnull=not f.approved)
    if f.uz_status is not None:
        queryset = queryset.filter(uz_status=f.uz_status)
    if f.active is not None:
        queryset = queryset.filter(active=f.active)
    if f.q:
        match = _NUMBER_QUERY.match(f.q)
        if match:
            queryset = queryset.filter(number=int(match.group(1)))
        else:
            queryset = queryset.filter(
                Q(question_ru__icontains=f.q)
                | Q(answer_ru__icontains=f.q)
                | Q(question_uz__icontains=f.q)
                | Q(answer_uz__icontains=f.q)
            )
    return queryset


def _username(user) -> str | None:
    return user.get_username() if user is not None else None


def entry_detail(request: HttpRequest, entry: KBEntry) -> dict:
    user = request.user
    events = entry.review_events.select_related("user")
    return {
        "id": entry.pk,
        "number": entry.number,
        "section": entry.section,
        "question_ru": entry.question_ru,
        "answer_ru": entry.answer_ru,
        "question_uz": entry.question_uz,
        "answer_uz": entry.answer_uz,
        "risk_tier": entry.risk_tier,
        "needs_review": entry.needs_review,
        "review_note": entry.review_note,
        "approved": entry.approved,
        "approved_by": _username(entry.approved_by),
        "approved_at": entry.approved_at,
        "active": entry.active,
        "uz_status": entry.uz_status,
        "uz_approved_by": _username(entry.uz_approved_by),
        "uz_approved_at": entry.uz_approved_at,
        "events": [
            {"action": e.action, "user": _username(e.user), "at": e.created_at} for e in events
        ],
        "can": {
            "draft_uz": user.has_perm(PERM_DRAFT_UZ),
            "approve_uz": user.has_perm(PERM_APPROVE_UZ),
            "approve": user.has_perm(PERM_APPROVE),
            "clear_needs_review": user.has_perm(PERM_APPROVE),
        },
    }


def _entry(number: int) -> KBEntry:
    return get_object_or_404(
        KBEntry.objects.select_related("approved_by", "uz_approved_by"), number=number
    )


# ------------------------------------------------------------------ endpoints


@router.get("/meta", response=MetaOut, summary="Sections and review counters")
def api_meta(request: HttpRequest):
    require_perm(request, PERM_VIEW)
    sections = (
        KBEntry.objects.exclude(section="")
        .values("section")
        .annotate(count=Count("id"), first=Min("number"))
        .order_by("first")
    )
    entries = KBEntry.objects.all()
    return {
        "sections": [{"name": s["section"], "count": s["count"]} for s in sections],
        "counts": {
            "total": entries.count(),
            "needs_review": entries.filter(needs_review=True).count(),
            "approved": entries.filter(approved_at__isnull=False).count(),
            "uz_draft": entries.filter(uz_status=UzStatus.DRAFT).count(),
            "uz_approved": entries.filter(uz_status=UzStatus.APPROVED).count(),
        },
        "risk_tiers": [int(t) for t in RiskTier.values],
        "uz_status": list(UzStatus.values),
    }


@router.get("/entries", response=EntryPage, summary="Filtered KB list, by number")
def api_entries(request: HttpRequest, filters: Query[EntryFilters], page: Query[PageParams]):
    require_perm(request, PERM_VIEW)
    queryset = apply_filters(KBEntry.objects.all(), filters).order_by("number")
    result = paginate(queryset, page)
    result["items"] = [
        {
            "number": e.number,
            "section": e.section,
            "question_ru": e.question_ru,
            "risk_tier": e.risk_tier,
            "needs_review": e.needs_review,
            "approved": e.approved,
            "uz_status": e.uz_status,
            "active": e.active,
        }
        for e in result["items"]
    ]
    return result


@router.get(
    "/entries/numbers",
    response=list[int],
    summary="Entry numbers matching the filters (prev/next navigation)",
)
def api_entry_numbers(request: HttpRequest, filters: Query[EntryFilters]):
    require_perm(request, PERM_VIEW)
    queryset = apply_filters(KBEntry.objects.all(), filters).order_by("number")
    return list(queryset.values_list("number", flat=True))


@router.get("/entries/{number}", response=EntryDetail, summary="One entry for the review page")
def api_entry(request: HttpRequest, number: int):
    require_perm(request, PERM_VIEW)
    return entry_detail(request, _entry(number))


@router.put("/entries/{number}/uz", response=EntryDetail, summary="Save the Uzbek draft")
def api_save_uz_draft(request: HttpRequest, number: int, payload: UzDraftIn):
    require_perm(request, PERM_DRAFT_UZ)
    entry = _entry(number)
    entry.save_uz_draft(request.user, payload.question_uz, payload.answer_uz)
    log_action(request.user, entry, ReviewAction.SAVE_UZ_DRAFT.value)
    return entry_detail(request, entry)


@router.post("/entries/{number}/approve-uz", response=EntryDetail, summary="Approve Uzbek text")
def api_approve_uz(request: HttpRequest, number: int):
    require_perm(request, PERM_APPROVE_UZ)
    entry = _entry(number)
    if not entry.approve_uz(request.user):
        raise HttpError(409, "the entry has no Uzbek text to approve")
    log_action(request.user, entry, ReviewAction.APPROVE_UZ.value)
    return entry_detail(request, entry)


@router.post("/entries/{number}/approve", response=EntryDetail, summary="Approve Russian text")
def api_approve(request: HttpRequest, number: int):
    require_perm(request, PERM_APPROVE)
    entry = _entry(number)
    entry.approve(request.user)
    log_action(request.user, entry, ReviewAction.APPROVE_RU.value)
    return entry_detail(request, entry)


@router.post(
    "/entries/{number}/clear-review", response=EntryDetail, summary="Clear the review flag"
)
def api_clear_review(request: HttpRequest, number: int):
    require_perm(request, PERM_APPROVE)
    entry = _entry(number)
    if not entry.needs_review:
        raise HttpError(409, "the entry is not flagged for review")
    entry.clear_needs_review(request.user)
    log_action(request.user, entry, ReviewAction.CLEAR_NEEDS_REVIEW.value)
    return entry_detail(request, entry)
