from __future__ import annotations

import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from calls.models import Call, Turn
from escalations.models import Escalation

START = {"direction": "inbound", "from_number": "+998 90 123-45-67", "to_number": "+998712000000"}


def post_json(client: Client, url: str, payload: dict):
    return client.post(url, data=json.dumps(payload), content_type="application/json")


@pytest.mark.django_db
def test_auth_required():
    anon = Client()
    assert post_json(anon, "/api/calls/start", START).status_code == 401
    bad = Client(headers={"Authorization": "Bearer nope"})
    assert post_json(bad, "/api/calls/start", START).status_code == 401


@pytest.mark.django_db
def test_start_call_normalises_phones(api_client):
    r = post_json(api_client, "/api/calls/start", START)
    assert r.status_code == 201, r.content
    body = r.json()
    assert body["from_number"] == "+998901234567" and body["ended_at"] is None
    assert Call.objects.get(pk=body["id"]).direction == "inbound"


@pytest.mark.django_db
def test_start_call_validation(api_client):
    r = post_json(api_client, "/api/calls/start", {**START, "from_number": "abc"})
    assert r.status_code == 422
    r = post_json(api_client, "/api/calls/start", {**START, "lead_id": 999})
    assert r.status_code == 404


@pytest.mark.django_db
def test_turns_are_idempotent_by_idx(api_client, call, kb_entries):
    url = f"/api/calls/{call.pk}/turns"
    turn = {
        "idx": 3,
        "speaker": "agent",
        "text": "answer",
        "lang": "uz",
        "state": "QA",
        "kb_entry_id": kb_entries[511].pk,
        "retrieval_score": 0.91,
        "latency_ms": 640,
    }
    assert post_json(api_client, url, turn).status_code == 201
    r = post_json(api_client, url, {**turn, "text": "answer v2"})
    assert r.status_code == 200
    assert Turn.objects.filter(call=call).count() == 1
    assert Turn.objects.get(call=call, idx=3).text == "answer v2"
    assert r.json()["kb_entry_id"] == kb_entries[511].pk


@pytest.mark.django_db
def test_turn_validation(api_client, call):
    url = f"/api/calls/{call.pk}/turns"
    base = {"idx": 0, "speaker": "caller", "text": "hi", "lang": "ru", "state": "LISTEN"}
    assert post_json(api_client, url, {**base, "kb_entry_id": 12345}).status_code == 422
    assert post_json(api_client, url, {**base, "state": "NOPE"}).status_code == 422
    assert post_json(api_client, url, {**base, "retrieval_score": 1.5}).status_code == 422
    assert post_json(api_client, "/api/calls/999/turns", base).status_code == 404


@pytest.mark.django_db
def test_finish_with_recording_and_escalation(api_client, call, local_recordings):
    wav = SimpleUploadedFile("rec.wav", b"RIFF-demo", content_type="audio/wav")
    r = api_client.post(
        f"/api/calls/{call.pk}/finish",
        data={
            "outcome": "escalate_human",
            "final_state": "CLOSE",
            "intake_json": json.dumps({"hard_stop": "pregnant"}),
            "escalation_reason": "hard_stop",
            "escalation_callback_phone": "+998 93 555 01 01",
            "escalation_notes": "caller is pregnant",
            "needs_review": "true",
            "recording": wav,
        },
    )
    assert r.status_code == 200, r.content
    call.refresh_from_db()
    assert call.outcome == "escalate_human" and call.needs_review
    assert call.intake_json == {"hard_stop": "pregnant"}
    assert call.recording_url.startswith("local://") and call.duration_s is not None
    esc = Escalation.objects.get(call=call)
    assert esc.callback_phone == "+998935550101" and esc.notes == "caller is pregnant"


@pytest.mark.django_db
def test_finish_errors(api_client, call):
    url = f"/api/calls/{call.pk}/finish"
    r = api_client.post(url, data={"outcome": "escalate_qa", "final_state": "CLOSE"})
    assert r.status_code == 422 and "escalation_reason" in r.json()["detail"]
    bad_intake = {"outcome": "recommend_product", "final_state": "CLOSE", "intake_json": "[1]"}
    assert api_client.post(url, data=bad_intake).status_code == 422
    ok = {"outcome": "recommend_product", "final_state": "CLOSE"}
    assert api_client.post(url, data=ok).status_code == 200
    assert api_client.post(url, data=ok).status_code == 409


@pytest.mark.django_db
def test_full_worker_flow(api_client, kb_entries):
    started = {**START, "started_at": timezone.now().isoformat()}
    call_id = post_json(api_client, "/api/calls/start", started).json()["id"]
    for idx, speaker in enumerate(("agent", "caller", "agent")):
        body = {"idx": idx, "speaker": speaker, "text": f"t{idx}", "lang": "ru", "state": "INTAKE"}
        if speaker == "agent":
            body["kb_entry_id"] = kb_entries[9].pk
        assert post_json(api_client, f"/api/calls/{call_id}/turns", body).status_code == 201
    r = api_client.post(
        f"/api/calls/{call_id}/finish",
        data={"outcome": "recommend_product", "final_state": "CLOSE"},
    )
    assert r.status_code == 200
    assert Call.objects.get(pk=call_id).turns.count() == 3


@pytest.mark.django_db
def test_turn_stage_latencies(api_client, call):
    """Phase 2a: the voice pipeline posts per-stage latencies with each turn."""
    url = f"/api/calls/{call.pk}/turns"
    base = {"idx": 0, "speaker": "caller", "text": "hi", "lang": "ru", "state": "LISTEN"}
    stages = {"vad_end_ms": 210, "stt_final_ms": 640}
    r = post_json(api_client, url, {**base, "stages": stages})
    assert r.status_code == 201
    turn = Turn.objects.get(call=call, idx=0)
    assert turn.stages_json == stages and turn.stages_display == "vad 210 · stt 640"
    agent = {**base, "idx": 1, "speaker": "agent", "state": "RULES"}
    r = post_json(
        api_client,
        url,
        {
            **agent,
            "stages": {
                "rules_retrieval_ms": 55,
                "llm_first_token_ms": 900,
                "tts_first_chunk_ms": 180,
            },
        },
    )
    assert r.status_code == 201
    assert Turn.objects.get(call=call, idx=1).stages_display == "rules 55 · llm 900 · tts 180"
    r = post_json(
        api_client,
        url,
        {**agent, "stages": {"tts_first_chunk_ms": 180, "interrupted_after_ms": 2750}},
    )
    assert r.status_code == 200  # re-post of idx 1 after a barge-in
    assert Turn.objects.get(call=call, idx=1).stages_display == "tts 180 · interrupted 2750"
    assert post_json(api_client, url, {**base, "stages": {"bogus_ms": 1}}).status_code == 422
    assert post_json(api_client, url, {**base, "stages": {"vad_end_ms": -1}}).status_code == 422
    assert post_json(api_client, url, {**base, "idx": 2}).status_code == 201  # stages optional
    assert Turn.objects.get(call=call, idx=2).stages_json == {}
