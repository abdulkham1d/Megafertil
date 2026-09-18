"""Call lifecycle operations shared by the API and the simulate_call command.

Kept free of HTTP so the rules they enforce (one finish per call, an escalation row
whenever the outcome escalates, recordings into storage) are the same for every caller.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePosixPath

from django.db import transaction
from django.utils import timezone

from calls.models import Call, CallDirection
from core.choices import ESCALATING_OUTCOMES
from core.storage import WAV_CONTENT_TYPE, get_storage, recording_key
from escalations.models import Escalation
from leads.models import Lead

MAX_RECORDING_BYTES = 200 * 1024 * 1024  # ~100 min of 16 kHz 16-bit mono


class CallAlreadyFinishedError(ValueError):
    pass


class EscalationRequiredError(ValueError):
    pass


class RecordingTooLargeError(ValueError):
    pass


@dataclass(frozen=True)
class EscalationSpec:
    reason: str
    callback_phone: str | None = None
    notes: str = ""


@dataclass(frozen=True)
class RecordingUpload:
    data: bytes
    filename: str = "recording.wav"
    content_type: str = WAV_CONTENT_TYPE


def link_lead(call: Call) -> None:
    """Attach the most recent lead with the caller's number, if any."""
    if call.lead_id is not None:
        return
    lead = Lead.objects.filter(phone=call.caller_number).order_by("-created_at").first()
    if lead is not None:
        call.lead = lead


def start_call(
    *,
    direction: str,
    from_number: str,
    to_number: str,
    started_at: datetime | None = None,
    lead: Lead | None = None,
    language_detected: str = "",
) -> Call:
    call = Call(
        direction=direction,
        from_number=from_number,
        to_number=to_number,
        started_at=started_at or timezone.now(),
        lead=lead,
        language_detected=language_detected,
    )
    link_lead(call)
    call.save()
    return call


def store_recording(call: Call, upload: RecordingUpload) -> str:
    if len(upload.data) > MAX_RECORDING_BYTES:
        raise RecordingTooLargeError(f"{len(upload.data)} bytes > {MAX_RECORDING_BYTES}")
    ext = PurePosixPath(upload.filename).suffix.lstrip(".").lower() or "wav"
    key = recording_key(call.pk, call.started_at, ext)
    return get_storage().put(key, upload.data, upload.content_type)


@transaction.atomic
def finish_call(
    call: Call,
    *,
    outcome: str,
    final_state: str,
    intake: dict | None = None,
    ended_at: datetime | None = None,
    language_detected: str | None = None,
    needs_review: bool = False,
    escalation: EscalationSpec | None = None,
    recording: RecordingUpload | None = None,
) -> Call:
    """Finalise a call. Enforces CLAUDE.md rules 3/9: an escalating outcome must carry an
    escalation (callback captured), and the recording lands in storage with no manual step."""
    if call.finished:
        raise CallAlreadyFinishedError(call.pk)
    if outcome in ESCALATING_OUTCOMES and escalation is None:
        raise EscalationRequiredError(outcome)

    call.outcome = outcome
    call.final_state = final_state
    call.intake_json = intake or {}
    call.ended_at = ended_at or timezone.now()
    call.duration_s = max(0, int((call.ended_at - call.started_at).total_seconds()))
    call.needs_review = needs_review
    if language_detected:
        call.language_detected = language_detected
    if recording is not None:
        call.recording_url = store_recording(call, recording)
    call.save()

    if escalation is not None:
        Escalation.objects.create(
            call=call,
            reason=escalation.reason,
            callback_phone=escalation.callback_phone or call.caller_number,
            notes=escalation.notes,
        )
    return call


def is_inbound(call: Call) -> bool:
    return call.direction == CallDirection.INBOUND
