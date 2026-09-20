"""Call endpoints of the CRM UI (`/api/ui/calls*`): list filters, the call page payload
(turns with KB numbers and stages, escalations, intake) and the recording stream."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from calls.models import Call, CallDirection, Turn
from calls.services import EscalationSpec, RecordingUpload, finish_call
from core.choices import CallOutcome, DialogueState, Intent, Speaker

CALLS = "/api/ui/calls"


def make_call(
    *, started_at, lang="ru", outcome=CallOutcome.RECOMMEND_PRODUCT, escalate=False, recording=None
):
    call = Call.objects.create(
        direction=CallDirection.INBOUND,
        from_number="+998901234567",
        to_number="+998712000000",
        started_at=started_at,
        language_detected=lang,
    )
    escalation = (
        EscalationSpec(reason="request_human", callback_phone=None, notes="") if escalate else None
    )
    if escalate and outcome not in {CallOutcome.ESCALATE_HUMAN, CallOutcome.ESCALATE_QA}:
        outcome = CallOutcome.ESCALATE_HUMAN
    finish_call(
        call,
        outcome=outcome,
        final_state=DialogueState.CLOSE,
        intake={"who": "both", "months_trying": 8},
        ended_at=started_at + timedelta(seconds=90),
        escalation=escalation,
        recording=RecordingUpload(recording) if recording else None,
    )
    return call


@pytest.fixture
def calls(db):
    now = timezone.now().replace(microsecond=0)
    return {
        "old_uz": make_call(started_at=now - timedelta(days=10), lang="uz"),
        "ru_escalated": make_call(
            started_at=now - timedelta(days=2),
            lang="ru",
            outcome=CallOutcome.ESCALATE_HUMAN,
            escalate=True,
        ),
        "today": make_call(
            started_at=now - timedelta(hours=1), lang="ru", recording=b"RIFF-fake-wav"
        ),
    }


# ------------------------------------------------------------------ list


@pytest.mark.django_db
def test_list_is_newest_first_with_summary_fields(consultant_client, calls):
    r = consultant_client.get(CALLS)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 3
    ids = [c["id"] for c in body["items"]]
    assert ids == [calls["today"].pk, calls["ru_escalated"].pk, calls["old_uz"].pk]
    today = body["items"][0]
    assert today["has_recording"] is True and today["has_escalation"] is False
    assert today["language_detected"] == "ru" and today["outcome"] == "recommend_product"
    assert today["duration_s"] == 90 and today["caller_number"] == "+998901234567"
    assert today["turns_count"] == 0 and today["needs_review"] is False
    escalated = body["items"][1]
    assert escalated["has_escalation"] is True and escalated["open_escalations"] == 1


@pytest.mark.django_db
def test_list_filters(consultant_client, calls):
    def ids(**params):
        r = consultant_client.get(CALLS, params)
        assert r.status_code == 200, r.content
        return [c["id"] for c in r.json()["items"]]

    # the "today" call was created an hour ago: derive the date from it, not from the
    # clock, so the test does not fail in the hour after midnight
    today = timezone.localdate(calls["today"].started_at)
    assert ids(lang="uz") == [calls["old_uz"].pk]
    assert ids(outcome="escalate_human") == [calls["ru_escalated"].pk]
    assert ids(has_escalation="true") == [calls["ru_escalated"].pk]
    assert set(ids(has_escalation="false")) == {calls["today"].pk, calls["old_uz"].pk}
    assert ids(date_from=today.isoformat()) == [calls["today"].pk]
    assert ids(date_to=(today - timedelta(days=5)).isoformat()) == [calls["old_uz"].pk]
    assert ids(
        date_from=(today - timedelta(days=3)).isoformat(),
        date_to=(today - timedelta(days=1)).isoformat(),
    ) == [calls["ru_escalated"].pk]
    assert ids(has_recording="true") == [calls["today"].pk]
    assert ids(q="+998901234567") and ids(q="555") == []
    assert consultant_client.get(CALLS, {"outcome": "bogus"}).status_code == 422
    assert consultant_client.get(CALLS, {"date_from": "yesterday"}).status_code == 422
    r = consultant_client.get(CALLS, {"page_size": 2, "page": 2})
    assert [c["id"] for c in r.json()["items"]] == [calls["old_uz"].pk]


# ------------------------------------------------------------------ detail


@pytest.mark.django_db
def test_detail_has_turns_with_kb_numbers_stages_and_escalations(
    consultant_client, calls, kb_entries
):
    call = calls["ru_escalated"]
    t0 = call.started_at
    Turn.objects.create(
        call=call,
        idx=0,
        speaker=Speaker.AGENT,
        text="Здравствуйте",
        lang="ru",
        state=DialogueState.GREETING,
        ts=t0,
    )
    Turn.objects.create(
        call=call,
        idx=1,
        speaker=Speaker.CALLER,
        text="Как хранить?",
        lang="ru",
        intent=Intent.PRODUCT_QUESTION,
        state=DialogueState.QA,
        stages_json={"vad_end_ms": 600, "stt_final_ms": 2400},
        ts=t0 + timedelta(seconds=5),
    )
    Turn.objects.create(
        call=call,
        idx=2,
        speaker=Speaker.AGENT,
        text="В сухом месте.",
        lang="ru",
        state=DialogueState.QA,
        kb_entry=kb_entries[512],
        retrieval_score=0.93,
        latency_ms=800,
        stages_json={
            "rules_retrieval_ms": 90,
            "llm_first_token_ms": 500,
            "tts_first_chunk_ms": 110,
        },
        ts=t0 + timedelta(seconds=9),
    )
    r = consultant_client.get(f"{CALLS}/{call.pk}")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == call.pk and body["outcome"] == "escalate_human"
    assert body["intake_json"] == {"who": "both", "months_trying": 8}
    assert body["has_recording"] is False
    assert body["escalations"][0]["reason"] == "request_human"
    assert body["escalations"][0]["callback_phone"] == "+998901234567"
    assert body["escalations"][0]["resolved"] is False
    turns = body["turns"]
    assert [t["idx"] for t in turns] == [0, 1, 2]
    assert turns[0]["kb_number"] is None and turns[0]["offset_s"] == 0
    assert turns[1]["speaker"] == "caller" and turns[1]["intent"] == "product_question"
    assert turns[1]["stages"] == {"vad_end_ms": 600, "stt_final_ms": 2400}
    assert turns[1]["offset_s"] == 5
    answer = turns[2]
    assert answer["kb_number"] == 512 and answer["kb_entry_id"] == kb_entries[512].pk
    assert answer["retrieval_score"] == 0.93 and answer["latency_ms"] == 800
    assert answer["stages"]["tts_first_chunk_ms"] == 110 and answer["offset_s"] == 9
    assert consultant_client.get(f"{CALLS}/999999").status_code == 404


# ------------------------------------------------------------------ recording


@pytest.mark.django_db
def test_recording_streams_behind_the_session(consultant_client, calls):
    url = f"{CALLS}/{calls['today'].pk}/recording"
    r = consultant_client.get(url)
    assert r.status_code == 200 and r.content == b"RIFF-fake-wav"
    assert r["Content-Type"] == "audio/wav" and r["Accept-Ranges"] == "bytes"
    part = consultant_client.get(url, HTTP_RANGE="bytes=0-3")
    assert part.status_code == 206 and part.content == b"RIFF"
    assert consultant_client.get(f"{CALLS}/{calls['old_uz'].pk}/recording").status_code == 404
    missing = calls["today"]
    missing.recording_url = "local://calls/missing.wav"
    missing.save()
    assert consultant_client.get(url).status_code == 404
    assert Client().get(url).status_code == 401
