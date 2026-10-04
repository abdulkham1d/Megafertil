"""The call language is set once from the CRM, Uzbek by default, and stays fixed for the
call (owner decision 2026-10-04): no switch on what the STT detects."""

from __future__ import annotations

import httpx

from agent.config import AgentConfig, Endpoints
from agent.crm_client import DEFAULT_CALL_LANGUAGE, call_language
from agent.tests.voice.conftest import NO, OPENING, line, run_wav_session
from agent.voice.dialogue import LanguagePolicy


def test_an_uzbek_call_greets_in_uzbek_and_never_switches(tmp_path, voice_kb):
    result, session = run_wav_session(
        lines=[line(OPENING), line(NO)],
        transcripts=[("Здравствуйте, хочу проконсультироваться.", "ru"), "На этот номер."],
        tmp_path=tmp_path,
        kb=voice_kb,
        record=False,
        call_lang="uz",
    )
    s = result.session
    agent_turns = result.agent_turns
    assert agent_turns[0].text.startswith("Assalomu alaykum")  # disclosure in Uzbek (rule 6)
    assert {p["session"] for k, p in result.events if k == "language"} == {"uz"}
    assert s.lang == "uz"  # the CRM call is recorded as an Uzbek call
    assert agent_turns[1].text.startswith("Kechirasiz, o'zbek tilida")
    assert all(t.kb_entry_id is None for t in agent_turns)
    assert s.closed and s.callback_phone == session.agent_config.caller_number


def test_a_russian_call_stays_russian_on_a_confident_uzbek_utterance(tmp_path, voice_kb):
    result, _session = run_wav_session(
        lines=[line(OPENING)],
        transcripts=[("Salom, menga o'zbek tilida maslahat kerak.", "uz")],
        tmp_path=tmp_path,
        kb=voice_kb,
        record=False,
        call_lang="ru",
    )
    assert result.agent_turns[0].text.startswith("Здравствуйте")
    assert {p["session"] for k, p in result.events if k == "language"} == {"ru"}
    assert (
        result.session.escalation is None
        or "not yet available" not in result.session.escalation.notes
    )


def test_a_locked_policy_only_logs():
    policy = LanguagePolicy(current="uz", locked=True)
    assert [policy.observe(lang, 1.0) for lang in ("ru", "ru", "uz")] == ["uz", "uz", "uz"]
    assert policy.history == [("ru", 1.0), ("ru", 1.0), ("uz", 1.0)]


def _config(token: str = "tok") -> AgentConfig:
    return AgentConfig(endpoints=Endpoints(crm_url="http://crm:8000", crm_token=token))


def test_the_lookup_asks_the_crm_and_falls_back_to_uzbek():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(
            (request.url.path, request.url.params["phone"], request.headers["authorization"])
        )
        return httpx.Response(200, json={"language": "ru", "source": "lead", "lead_id": 4})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert call_language(_config(), "+998901234567", client=client) == "ru"
    assert seen == [("/api/leads/call-language", "+998901234567", "Bearer tok")]

    def broken(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    down = httpx.Client(transport=httpx.MockTransport(broken))
    assert call_language(_config(), "+998901234567", client=down) == DEFAULT_CALL_LANGUAGE == "uz"
    assert call_language(_config(token=""), "+998901234567") == "uz"  # no CRM configured
