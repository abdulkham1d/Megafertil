"""Call endpoints for the agent worker. See docs/API.md for the contract."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Literal

from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import File, Form, Router, Schema, Status, UploadedFile
from ninja.errors import HttpError
from pydantic import Field, field_validator

from calls.models import Call, Turn
from calls.services import (
    CallAlreadyFinishedError,
    EscalationRequiredError,
    EscalationSpec,
    RecordingTooLargeError,
    RecordingUpload,
    finish_call,
    start_call,
)
from core.choices import CallOutcome, DialogueState, Intent, Language
from core.schemas import clean_phone
from core.storage import WAV_CONTENT_TYPE
from escalations.models import EscalationReason
from kb.models import KBEntry
from leads.models import Lead

router = Router(tags=["calls"])

Lang = Literal["uz", "ru"]
State = Literal["GREETING", "LISTEN", "INTAKE", "RULES", "QA", "CLOSE"]
Outcome = Literal[
    "route_andrologist",
    "route_reproductologist",
    "recommend_product",
    "route_doctor_and_product",
    "escalate_human",
    "escalate_qa",
    "no_answer",
    "voicemail",
]
IntentName = Literal[
    "intake_answer", "product_question", "off_topic", "small_talk", "request_human", "goodbye"
]
Reason = Literal[
    "hard_stop", "request_human", "low_confidence", "off_topic_limit", "intake_incomplete", "other"
]

assert set(Outcome.__args__) == set(CallOutcome.values)  # keep the literals honest
assert set(State.__args__) == set(DialogueState.values)
assert set(IntentName.__args__) == set(Intent.values)
assert set(Reason.__args__) == set(EscalationReason.values)
assert set(Lang.__args__) == set(Language.values)


class CallStartIn(Schema):
    direction: Literal["inbound", "outbound"]
    from_number: str
    to_number: str
    started_at: datetime | None = None
    lead_id: int | None = None
    language_detected: Lang | None = None

    @field_validator("from_number", "to_number")
    @classmethod
    def _phone(cls, v: str) -> str:
        return clean_phone(v)


class CallOut(Schema):
    id: int
    lead_id: int | None
    direction: str
    from_number: str
    to_number: str
    started_at: datetime
    ended_at: datetime | None
    duration_s: int | None
    outcome: str
    final_state: str
    language_detected: str
    recording_url: str
    needs_review: bool


STAGE_KEYS = frozenset(
    {
        "vad_end_ms",
        "stt_final_ms",
        "rules_retrieval_ms",
        "llm_first_token_ms",
        "tts_first_chunk_ms",
        "interrupted_after_ms",  # the caller barged in this long after the agent started
    }
)


class TurnIn(Schema):
    idx: int = Field(ge=0)
    speaker: Literal["caller", "agent"]
    text: str
    lang: Lang
    state: State
    intent: IntentName | None = None
    kb_entry_id: int | None = None
    retrieval_score: float | None = Field(default=None, ge=0.0, le=1.0)
    latency_ms: int | None = Field(default=None, ge=0)
    # Voice pipeline stage latencies (ms), keys from STAGE_KEYS; omitted for text sessions.
    stages: dict[str, int] | None = None
    ts: datetime | None = None

    @field_validator("stages")
    @classmethod
    def _stage_keys(cls, v: dict[str, int] | None) -> dict[str, int] | None:
        if v is None:
            return None
        unknown = set(v) - STAGE_KEYS
        if unknown:
            raise ValueError(f"unknown stage keys: {sorted(unknown)}")
        if any(ms < 0 for ms in v.values()):
            raise ValueError("stage latencies must be >= 0")
        return v


class TurnOut(Schema):
    id: int
    call_id: int
    idx: int
    speaker: str
    kb_entry_id: int | None


class CallFinishIn(Schema):
    """Multipart form fields (the recording travels in the same request)."""

    outcome: Outcome
    final_state: State
    intake_json: str = "{}"
    ended_at: datetime | None = None
    language_detected: Lang | None = None
    needs_review: bool = False
    escalation_reason: Reason | None = None
    escalation_callback_phone: str | None = None
    escalation_notes: str = ""

    @field_validator("intake_json")
    @classmethod
    def _json_object(cls, v: str) -> str:
        parsed = json.loads(v or "{}")
        if not isinstance(parsed, dict):
            raise ValueError("intake_json must be a JSON object")
        return v or "{}"

    @field_validator("escalation_callback_phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        return clean_phone(v) if v else None


@router.post("/start", response={201: CallOut}, summary="Register a call when it is answered")
def api_start_call(request: HttpRequest, payload: CallStartIn):
    lead = None
    if payload.lead_id is not None:
        lead = get_object_or_404(Lead, pk=payload.lead_id)
    call = start_call(
        direction=payload.direction,
        from_number=payload.from_number,
        to_number=payload.to_number,
        started_at=payload.started_at,
        lead=lead,
        language_detected=payload.language_detected or "",
    )
    return Status(201, call)


@router.post(
    "/{call_id}/turns",
    response={201: TurnOut, 200: TurnOut},
    summary="Append (or re-send) one turn",
)
def api_add_turn(request: HttpRequest, call_id: int, payload: TurnIn):
    """Idempotent on (call, idx): re-posting the same idx updates the row and returns 200."""
    call = get_object_or_404(Call, pk=call_id)
    kb_entry = None
    if payload.kb_entry_id is not None:
        kb_entry = KBEntry.objects.filter(pk=payload.kb_entry_id).first()
        if kb_entry is None:
            raise HttpError(422, f"kb_entry_id {payload.kb_entry_id} does not exist")
    turn, created = Turn.objects.update_or_create(
        call=call,
        idx=payload.idx,
        defaults={
            "speaker": payload.speaker,
            "text": payload.text,
            "lang": payload.lang,
            "state": payload.state,
            "intent": payload.intent or "",
            "kb_entry": kb_entry,
            "retrieval_score": payload.retrieval_score,
            "latency_ms": payload.latency_ms,
            "stages_json": payload.stages or {},
            "ts": payload.ts or timezone.now(),
        },
    )
    return Status(201 if created else 200, turn)


@router.post("/{call_id}/finish", response={200: CallOut}, summary="Finalise a call")
def api_finish_call(
    request: HttpRequest,
    call_id: int,
    payload: Form[CallFinishIn],
    recording: UploadedFile | None = File(None),  # noqa: B008 (Ninja's documented idiom)
):
    """Sets outcome/state/intake, stores the recording in MinIO, creates the Escalation
    when the outcome escalates (escalation_reason is then required)."""
    call = get_object_or_404(Call, pk=call_id)
    escalation = None
    if payload.escalation_reason:
        escalation = EscalationSpec(
            reason=payload.escalation_reason,
            callback_phone=payload.escalation_callback_phone,
            notes=payload.escalation_notes,
        )
    upload = None
    if recording is not None:
        upload = RecordingUpload(
            data=recording.read(),
            filename=recording.name or "recording.wav",
            content_type=recording.content_type or WAV_CONTENT_TYPE,
        )
    try:
        call = finish_call(
            call,
            outcome=payload.outcome,
            final_state=payload.final_state,
            intake=json.loads(payload.intake_json),
            ended_at=payload.ended_at,
            language_detected=payload.language_detected,
            needs_review=payload.needs_review,
            escalation=escalation,
            recording=upload,
        )
    except CallAlreadyFinishedError as exc:
        raise HttpError(409, "call is already finished") from exc
    except EscalationRequiredError as exc:
        raise HttpError(422, f"outcome {exc} requires escalation_reason") from exc
    except RecordingTooLargeError as exc:
        raise HttpError(413, str(exc)) from exc
    return Status(200, call)
