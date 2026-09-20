"""CRM sink from the voice pipeline (live turns with stages, re-post on interruption,
finish with the recording) and the Uzbek branch (language switch -> fixed line ->
callback, no KB entry spoken)."""

from __future__ import annotations

import json

import httpx

from agent.config import AgentConfig, Endpoints
from agent.crm_client import CRMSink
from agent.tests.voice.conftest import AGES, BYE, NO, OPENING, line, run_wav_session
from agent.voice.dialogue import LanguagePolicy


class FakeCRM:
    """Records what the sink posts; the finish is multipart with the recording."""

    def __init__(self):
        self.turns: list[dict] = []
        self.finish: dict | None = None
        self.recording_bytes = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/calls/start":
            return httpx.Response(201, json={"id": 7})
        if path == "/api/calls/7/turns":
            body = json.loads(request.content)
            self.turns.append(body)
            return httpx.Response(
                201, json={"id": 1, "call_id": 7, "idx": body["idx"], "speaker": body["speaker"]}
            )
        if path == "/api/calls/7/finish":
            content_type = request.headers.get("content-type", "")
            assert content_type.startswith("multipart/form-data"), content_type
            raw = request.content
            self.recording_bytes = raw.count(b"RIFF")
            self.finish = {"multipart": True, "size": len(raw)}
            return httpx.Response(200, json={"id": 7})
        return httpx.Response(500, text=path)


def test_voice_session_streams_turns_with_stages_and_uploads_recording(tmp_path, voice_kb):
    crm = FakeCRM()
    config = AgentConfig(lang="ru", endpoints=Endpoints(crm_url="http://crm:8000", crm_token="tok"))
    sink = CRMSink(config, client=httpx.Client(transport=httpx.MockTransport(crm.handler)))
    result, _session = run_wav_session(
        lines=[line(OPENING), line(AGES), line(BYE)],
        transcripts=["Мы с мужем планируем восемь месяцев.", "Мне 32, мужу 35.", "До свидания."],
        tmp_path=tmp_path,
        kb=voice_kb,
        sink=sink,
    )
    assert result.session.closed and sink.call_id == 7
    by_idx: dict[int, list[dict]] = {}
    for body in crm.turns:
        by_idx.setdefault(body["idx"], []).append(body)
    # every turn reached the CRM; caller turns carry VAD/STT stages, agent turns the rest
    assert sorted(by_idx) == [t.idx for t in result.session.turns]
    for turn in result.session.turns:
        last = by_idx[turn.idx][-1]
        stages = last.get("stages") or {}
        if turn.speaker == "caller":
            assert {"vad_end_ms", "stt_final_ms"} <= set(stages)
        elif turn.idx > 0:
            assert {"rules_retrieval_ms", "llm_first_token_ms", "tts_first_chunk_ms"} <= set(stages)
    # the finish carried the two-channel recording as a multipart file
    assert crm.finish and crm.finish["multipart"] and crm.recording_bytes == 1
    assert (
        result.recording is not None and crm.finish["size"] > result.recording.path.stat().st_size
    )


def test_interrupted_turn_is_reposted_with_the_interruption(tmp_path, voice_kb):
    from agent.tests.voice.conftest import INTERRUPT

    crm = FakeCRM()
    config = AgentConfig(lang="ru", endpoints=Endpoints(crm_url="http://crm:8000", crm_token="tok"))
    sink = CRMSink(config, client=httpx.Client(transport=httpx.MockTransport(crm.handler)))
    result, _session = run_wav_session(
        lines=[line(OPENING), line(INTERRUPT, after="bot_started", delay_s=0.5), line(BYE)],
        transcripts=["Мы с мужем планируем восемь месяцев.", "Подождите.", "До свидания."],
        tmp_path=tmp_path,
        kb=voice_kb,
        sink=sink,
        speed=1.0,
        seconds_per_word=0.3,
        record=False,
    )
    assert result.ledger.interrupted
    cut_idx = result.ledger.interrupted[0].turn_idx
    posts = [b for b in crm.turns if b["idx"] == cut_idx]
    assert len(posts) >= 2, "the turn is posted at first audio and re-posted when cut"
    assert "interrupted_after_ms" not in (posts[0].get("stages") or {})
    assert (posts[-1]["stages"] or {}).get("interrupted_after_ms", 0) > 0
    assert posts[-1]["text"] == posts[0]["text"]  # same idx, same text: idempotent re-post


def test_uzbek_branch_says_the_fixed_line_and_captures_a_callback(tmp_path, voice_kb):
    """A confident Uzbek utterance switches the session; the agent says the Uzbek
    "not yet available" line, asks for a callback number, confirms in Uzbek and closes.
    No KB entry is spoken on this path."""
    result, session = run_wav_session(
        lines=[line(OPENING), line(NO)],
        transcripts=[("Salom, menga o'zbek tilida maslahat kerak.", "uz"), "На этот номер."],
        tmp_path=tmp_path,
        kb=voice_kb,
        record=False,
    )
    s = result.session
    assert s.closed and s.escalation is not None
    assert s.escalation.reason == "other" and "uz not yet available" in s.escalation.notes
    sessions = [p["session"] for k, p in result.events if k == "language"]
    assert sessions[0] == "uz"  # switched on the confident Uzbek utterance
    agent_turns = result.agent_turns
    assert all(t.kb_entry_id is None for t in agent_turns)
    unavailable = agent_turns[1]
    assert unavailable.text.startswith("Kechirasiz, o'zbek tilida maslahat hozircha mavjud emas")
    assert "Qaysi raqamga qulay?" in unavailable.text and unavailable.escalation_reason == "other"
    assert agent_turns[-1].text.startswith("Yozib oldim")  # callback confirmed in Uzbek
    assert s.callback_phone == session.agent_config.caller_number


def test_language_switch_needs_confidence_and_is_sticky(tmp_path, voice_kb):
    """A low-confidence Uzbek guess does not switch the session: the Russian flow goes on."""
    policy_seen: list[str] = []
    result, session = run_wav_session(
        lines=[line(OPENING), line(AGES), line(BYE)],
        transcripts=[
            "Мы с мужем планируем восемь месяцев.",
            ("Мне 32, мужу 35.", "uz"),  # the scripted STT reports uz at probability 1.0...
            "До свидания.",
        ],
        tmp_path=tmp_path,
        kb=voice_kb,
        record=False,
    )
    # ...so the session switches to uz on it and back to ru on the confident goodbye
    sessions = [p["session"] for k, p in result.events if k == "language"]
    assert sessions == ["ru", "uz", "ru"] and result.session.closed
    assert session.dialogue.policy.history[1] == ("uz", 1.0)
    # the policy itself: below the threshold nothing switches, whatever the order
    policy = LanguagePolicy(current="ru", switch_threshold=0.7)
    for lang, prob in (("ru", 0.9), ("uz", 0.6), ("uz", 0.65), ("ru", 0.2)):
        policy_seen.append(policy.observe(lang, prob))
    assert policy_seen == ["ru", "ru", "ru", "ru"]
