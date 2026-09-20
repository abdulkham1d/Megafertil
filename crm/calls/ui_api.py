"""`/api/ui/calls*` — the calls list, the call page (turns with KB numbers, stages,
escalations, intake) and the recording stream, all behind the UI session."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from django.db.models import Count, Q, QuerySet
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from ninja import Query, Router, Schema
from pydantic import Field

from calls.api import Outcome
from calls.models import Call
from calls.views import range_response
from core.pagination import PageParams, paginate
from core.storage import RecordingNotFoundError, get_storage
from core.ui_auth import require_perm

router = Router(tags=["ui-calls"])

PERM_VIEW = "calls.view_call"


# ------------------------------------------------------------------ schemas


class CallFilters(Schema):
    date_from: date | None = None
    date_to: date | None = None
    lang: Literal["uz", "ru"] | None = None
    outcome: Outcome | None = None
    has_escalation: bool | None = None
    has_recording: bool | None = None
    needs_review: bool | None = None
    q: str | None = Field(default=None, max_length=100)


class CallListItem(Schema):
    id: int
    started_at: datetime
    ended_at: datetime | None
    direction: str
    from_number: str
    to_number: str
    caller_number: str
    language_detected: str
    outcome: str
    final_state: str
    duration_s: int | None
    has_recording: bool
    has_escalation: bool
    open_escalations: int
    needs_review: bool
    turns_count: int
    lead_name: str | None


class CallPage(Schema):
    items: list[CallListItem]
    total: int
    page: int
    page_size: int


class TurnOut(Schema):
    idx: int
    ts: datetime
    offset_s: int
    speaker: str
    text: str
    lang: str
    intent: str
    state: str
    kb_entry_id: int | None
    kb_number: int | None
    retrieval_score: float | None
    latency_ms: int | None
    stages: dict[str, int]


class EscalationOut(Schema):
    id: int
    reason: str
    callback_phone: str
    notes: str
    resolved: bool
    resolved_at: datetime | None
    assigned_to: str | None
    created_at: datetime


class LeadOut(Schema):
    id: int
    name: str
    phone: str


class CallDetail(CallListItem):
    intake_json: dict
    lead: LeadOut | None
    turns: list[TurnOut]
    escalations: list[EscalationOut]


# ------------------------------------------------------------------ helpers


def annotated_calls() -> QuerySet:
    return Call.objects.select_related("lead").annotate(
        escalations_count=Count("escalations", distinct=True),
        open_escalations_count=Count(
            "escalations", filter=Q(escalations__resolved=False), distinct=True
        ),
        turns_total=Count("turns", distinct=True),
    )


def apply_filters(queryset: QuerySet, f: CallFilters) -> QuerySet:
    if f.date_from:
        queryset = queryset.filter(started_at__date__gte=f.date_from)
    if f.date_to:
        queryset = queryset.filter(started_at__date__lte=f.date_to)
    if f.lang:
        queryset = queryset.filter(language_detected=f.lang)
    if f.outcome:
        queryset = queryset.filter(outcome=f.outcome)
    if f.has_escalation is not None:
        if f.has_escalation:
            queryset = queryset.filter(escalations_count__gt=0)
        else:
            queryset = queryset.filter(escalations_count=0)
    if f.has_recording is not None:
        if f.has_recording:
            queryset = queryset.exclude(recording_url="")
        else:
            queryset = queryset.filter(recording_url="")
    if f.needs_review is not None:
        queryset = queryset.filter(needs_review=f.needs_review)
    if f.q:
        queryset = queryset.filter(
            Q(from_number__icontains=f.q)
            | Q(to_number__icontains=f.q)
            | Q(lead__name__icontains=f.q)
            | Q(lead__phone__icontains=f.q)
        )
    return queryset


def call_item(call: Call) -> dict:
    return {
        "id": call.pk,
        "started_at": call.started_at,
        "ended_at": call.ended_at,
        "direction": call.direction,
        "from_number": call.from_number,
        "to_number": call.to_number,
        "caller_number": call.caller_number,
        "language_detected": call.language_detected,
        "outcome": call.outcome,
        "final_state": call.final_state,
        "duration_s": call.duration_s,
        "has_recording": bool(call.recording_url),
        "has_escalation": call.escalations_count > 0,
        "open_escalations": call.open_escalations_count,
        "needs_review": call.needs_review,
        "turns_count": call.turns_total,
        "lead_name": call.lead.name if call.lead else None,
    }


def _offset_s(call: Call, ts: datetime) -> int:
    return max(0, int((ts - call.started_at).total_seconds()))


def call_detail(call: Call) -> dict:
    turns = call.turns.select_related("kb_entry").order_by("idx")
    escalations = call.escalations.select_related("assigned_to").order_by("created_at")
    return {
        **call_item(call),
        "intake_json": call.intake_json or {},
        "lead": (
            {"id": call.lead.pk, "name": call.lead.name, "phone": call.lead.phone}
            if call.lead
            else None
        ),
        "turns": [
            {
                "idx": t.idx,
                "ts": t.ts,
                "offset_s": _offset_s(call, t.ts),
                "speaker": t.speaker,
                "text": t.text,
                "lang": t.lang,
                "intent": t.intent,
                "state": t.state,
                "kb_entry_id": t.kb_entry_id,
                "kb_number": t.kb_entry.number if t.kb_entry else None,
                "retrieval_score": t.retrieval_score,
                "latency_ms": t.latency_ms,
                "stages": t.stages_json or {},
            }
            for t in turns
        ],
        "escalations": [
            {
                "id": e.pk,
                "reason": e.reason,
                "callback_phone": e.callback_phone,
                "notes": e.notes,
                "resolved": e.resolved,
                "resolved_at": e.resolved_at,
                "assigned_to": e.assigned_to.get_username() if e.assigned_to else None,
                "created_at": e.created_at,
            }
            for e in escalations
        ],
    }


# ------------------------------------------------------------------ endpoints


@router.get("", response=CallPage, summary="Calls, newest first")
def api_calls(request: HttpRequest, filters: Query[CallFilters], page: Query[PageParams]):
    require_perm(request, PERM_VIEW)
    queryset = apply_filters(annotated_calls(), filters).order_by("-started_at", "-id")
    result = paginate(queryset, page)
    result["items"] = [call_item(c) for c in result["items"]]
    return result


@router.get("/{call_id}", response=CallDetail, summary="One call with its transcript")
def api_call(request: HttpRequest, call_id: int):
    require_perm(request, PERM_VIEW)
    return call_detail(get_object_or_404(annotated_calls(), pk=call_id))


@router.get("/{call_id}/recording", summary="Stream the recording (HTTP ranges)")
def api_recording(request: HttpRequest, call_id: int) -> HttpResponse:
    require_perm(request, PERM_VIEW)
    call = get_object_or_404(Call, pk=call_id)
    if not call.recording_url:
        raise Http404("no recording")
    try:
        obj = get_storage().get(call.recording_url)
    except RecordingNotFoundError as exc:
        raise Http404("recording missing from storage") from exc
    return range_response(request, obj.data, obj.content_type)
