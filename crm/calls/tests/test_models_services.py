from __future__ import annotations

from datetime import timedelta

import pytest
from django.db import IntegrityError
from django.utils import timezone

from calls.models import Call, CallDirection, OutboundTask, Turn
from calls.services import (
    CallAlreadyFinishedError,
    EscalationRequiredError,
    EscalationSpec,
    RecordingTooLargeError,
    RecordingUpload,
    finish_call,
    start_call,
)
from core.choices import CallOutcome, DialogueState
from escalations.models import Escalation, EscalationReason
from leads.models import Lead, LeadSource


@pytest.mark.django_db
def test_start_call_links_existing_lead_by_caller_number():
    lead = Lead.objects.create(phone="+998901234567", source=LeadSource.LANDING, language="ru")
    call = start_call(direction="inbound", from_number="+998901234567", to_number="+998712000000")
    assert call.lead == lead and call.caller_number == "+998901234567"
    outbound = start_call(
        direction="outbound", from_number="+998712000000", to_number="+998901234567"
    )
    assert outbound.lead == lead and outbound.caller_number == "+998901234567"


@pytest.mark.django_db
def test_finish_call_sets_duration_and_stores_recording(call, local_recordings):
    ended = call.started_at + timedelta(seconds=95)
    finish_call(
        call,
        outcome=CallOutcome.RECOMMEND_PRODUCT,
        final_state=DialogueState.CLOSE,
        intake={"months_trying": 8},
        ended_at=ended,
        language_detected="uz",
        recording=RecordingUpload(b"RIFFxxxx", "call.wav"),
    )
    call.refresh_from_db()
    assert call.duration_s == 95 and call.finished and call.language_detected == "uz"
    assert call.intake_json == {"months_trying": 8}
    assert call.recording_url.startswith("local://calls/")
    stored = local_recordings / call.recording_url.removeprefix("local://")
    assert stored.read_bytes() == b"RIFFxxxx"
    assert not Escalation.objects.exists()


@pytest.mark.django_db
def test_finish_twice_is_rejected(call):
    finish_call(call, outcome=CallOutcome.NO_ANSWER, final_state="")
    with pytest.raises(CallAlreadyFinishedError):
        finish_call(call, outcome=CallOutcome.NO_ANSWER, final_state="")


@pytest.mark.django_db
@pytest.mark.parametrize("outcome", [CallOutcome.ESCALATE_HUMAN, CallOutcome.ESCALATE_QA])
def test_escalating_outcome_requires_escalation(call, outcome):
    with pytest.raises(EscalationRequiredError):
        finish_call(call, outcome=outcome, final_state=DialogueState.CLOSE)
    assert not Call.objects.get(pk=call.pk).finished  # atomic: nothing persisted


@pytest.mark.django_db
def test_escalation_created_with_callback_defaulting_to_caller(call):
    finish_call(
        call,
        outcome=CallOutcome.ESCALATE_HUMAN,
        final_state=DialogueState.CLOSE,
        escalation=EscalationSpec(reason=EscalationReason.HARD_STOP, notes="pregnant"),
    )
    esc = Escalation.objects.get(call=call)
    assert esc.callback_phone == call.from_number
    assert esc.reason == "hard_stop" and not esc.resolved


@pytest.mark.django_db
def test_recording_too_large(call, monkeypatch):
    monkeypatch.setattr("calls.services.MAX_RECORDING_BYTES", 4)
    with pytest.raises(RecordingTooLargeError):
        finish_call(
            call,
            outcome=CallOutcome.VOICEMAIL,
            final_state=DialogueState.GREETING,
            recording=RecordingUpload(b"12345"),
        )


@pytest.mark.django_db
def test_turn_unique_per_call_idx(call):
    now = timezone.now()
    Turn.objects.create(
        call=call, idx=0, speaker="agent", text="hi", lang="ru", state="GREETING", ts=now
    )
    with pytest.raises(IntegrityError):
        Turn.objects.create(
            call=call, idx=0, speaker="caller", text="x", lang="ru", state="LISTEN", ts=now
        )


@pytest.mark.django_db
def test_str_and_outbound_task(call):
    lead = Lead.objects.create(phone="+998901234567", source=LeadSource.LANDING, language="ru")
    task = OutboundTask.objects.create(lead=lead, scheduled_at=timezone.now())
    assert str(task).startswith(str(lead)) and task.attempts == 0
    assert str(call).startswith(f"#{call.pk}")
    assert call.direction == CallDirection.INBOUND
