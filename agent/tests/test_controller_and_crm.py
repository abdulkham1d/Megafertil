"""Controller edge cases not covered by personas, the KB clients, and the CRM sink."""

from __future__ import annotations

import json

import httpx
import pytest

from agent.config import AgentConfig, Endpoints
from agent.crm_client import CRMSink, MemorySink
from agent.dialogue.phrases import load_phrases
from agent.kb import HttpKB, InMemoryKB, stem, tokens
from agent.llm.fake import FakeBackend
from agent.tests.conftest import run_script


# ------------------------------------------------------------------ controller
def test_llm_intent_failure_escalates_with_callback(make_controller):
    llm = FakeBackend(scripted=["???", "still bad"])
    c = make_controller(llm=llm)
    s = run_script(c, ["Мы с мужем планируем восемь месяцев.", "на этот номер"])
    assert (
        s.closed and s.escalation.reason == "other" and "LLM output invalid" in s.escalation.notes
    )
    assert s.outcome == "escalate_human" and s.callback_phone == c.config.caller_number
    assert any(t.escalation_reason == "other" for t in s.turns if t.speaker == "agent")


def test_llm_extraction_failure_escalates(make_controller):
    llm = FakeBackend()
    c = make_controller(llm=llm)
    c.start()
    llm.scripted = ['{"intent": "intake_answer"}', "not json", "not json"]
    c.handle("Мы с мужем планируем восемь месяцев.")
    assert c.session.awaiting_callback and c.session.escalation.reason == "other"


def test_callback_number_parsing(make_controller):
    c = make_controller()
    s = run_script(
        c, ["Хочу поговорить с человеком", "Позвоните на +998 (93) 555-01-01 после обеда"]
    )
    assert s.callback_phone == "+998935550101" and s.closed


def test_handle_after_close_is_noop(make_controller):
    c = make_controller()
    s = run_script(c, ["Спасибо, до свидания."])
    assert s.closed and c.handle("ещё что-то") == []


def test_product_question_in_qa_state_then_no_more(make_controller):
    c = make_controller()
    turns = [
        "Мы с мужем планируем ребёнка уже восемь месяцев.",
        "Мне 32, мужу 35.",
        "Беременностей не было.",
        "Нет, диагнозов не ставили.",
        "Сдавали спермограмму и УЗИ, всё в норме.",
        "Нет, не наблюдаемся.",
        "Нет, ЭКО не планируем.",
        "Нет, спасибо.",
    ]
    s = run_script(c, turns)
    assert s.state == "CLOSE" and s.closed and s.outcome == "recommend_product"
    assert s.turns[-1].kb_number == 9


def test_verdict_turns_cite_kb_and_scores(make_controller):
    sink = MemorySink()
    c = make_controller(sink=sink)
    s = run_script(
        c,
        [
            "Здравствуйте, у мужа варикоцеле второй степени.",
            "Мне 30, мужу 33.",
            "Год.",
            "Не было.",
            "Нет.",
            "Нет.",
            "пока",
        ],
    )
    verdict = next(t for t in s.turns if t.speaker == "agent" and t.state == "RULES")
    assert verdict.kb_number == 77 and verdict.kb_entry_id and verdict.retrieval_score == 1.0
    assert sink.closed is s and len(sink.turns) == len(s.turns)


def test_intent_safety_net_overrides_obvious_questions(make_controller):
    llm = FakeBackend()
    c = make_controller(llm=llm)
    c.start()
    llm.scripted = ['{"intent": "intake_answer"}']  # the model mislabels a product question
    turns = c.handle("Сколько капсул в упаковке и как принимать?")
    assert c.session.turns[-2].intent == "product_question"
    assert turns[0].kb_entry_id is not None or turns[0].escalation_reason
    llm.scripted = ['{"intent": "intake_answer"}']
    c.handle("Хочу поговорить с живым человеком")
    assert c.session.escalation and c.session.escalation.reason == "request_human"


def test_uz_session_requires_uz_kb(kb):
    assert kb.has_language("ru") and not kb.has_language("uz")


def test_uz_status_gates_the_uzbek_path():
    """Phase 2a: the Uzbek path may only speak entries whose Uzbek text is approved."""
    base = {
        "question_ru": "Как хранить препарат?",
        "answer_ru": "Сухо.",
        "question_uz": "Preparatni qanday saqlash kerak?",
        "answer_uz": "Quruq joyda.",
        "needs_review": False,
        "active": True,
        "risk_tier": 1,
    }
    entries = [
        {**base, "number": 1, "uz_status": "approved"},
        {**base, "number": 2, "uz_status": "draft"},
        {**base, "number": 3},  # no uz_status at all -> missing
    ]
    kb = InMemoryKB(entries, lang_packs=("ru", "uz"))
    assert kb.has_language("uz")
    assert [h.number for h in kb.search("qanday saqlash", "uz", 5)] == [1]
    assert kb.get(1, "uz").speakable and not kb.get(2, "uz").speakable
    assert not kb.get(3, "uz").speakable and kb.get(2, "ru").speakable
    draft_only = InMemoryKB([entries[1]], lang_packs=("ru", "uz"))
    assert not draft_only.has_language("uz")


def test_phrases_have_both_languages():
    ru, uz = load_phrases("ru"), load_phrases("uz")
    for key in ru.question_keys:
        assert ru.question(key) != uz.question(key)
    assert uz.get("greeting").startswith("Assalomu") and "avtomatik" in uz.get("greeting")
    assert "автоматическая" in ru.get("greeting")  # rule 6, AI disclosure
    for verdict in (
        "RECOMMEND_PRODUCT",
        "ROUTE_ANDROLOGIST",
        "ROUTE_REPRODUCTOLOGIST",
        "ROUTE_DOCTOR_AND_PRODUCT",
    ):
        assert ru.verdict_intro(verdict) and uz.verdict_intro(verdict)


# ------------------------------------------------------------------ KB clients
def test_lexical_stem_and_tokens():
    assert stem("капсулами") == "капсул" and stem("хранить") == "храни"
    assert tokens("Как хранить препарат?", frozenset({"как"})) == ["храни", "препар"]


def test_inmemory_kb_excludes_review_and_inactive():
    entries = [
        {
            "number": 1,
            "question_ru": "Как хранить препарат?",
            "answer_ru": "Сухо.",
            "needs_review": False,
            "active": True,
            "risk_tier": 1,
        },
        {
            "number": 2,
            "question_ru": "Как хранить препарат дома?",
            "answer_ru": "Секрет.",
            "needs_review": True,
            "active": True,
            "risk_tier": 3,
        },
        {
            "number": 3,
            "question_ru": "Как хранить препарат в дороге?",
            "answer_ru": "Нет.",
            "needs_review": False,
            "active": False,
            "risk_tier": 1,
        },
    ]
    kb = InMemoryKB(entries)
    hits = kb.search("Как хранить препарат?", "ru", 5)
    assert [h.number for h in hits] == [1]
    assert kb.get(2, "ru").needs_review and not kb.get(2, "ru").speakable
    assert kb.get(99, "ru") is None
    assert kb.search("x", "uz") == []


def test_http_kb_client():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer tok"
        if request.url.path == "/api/kb/search":
            body = json.loads(request.content)
            assert body == {"query": "как хранить", "lang": "ru", "top_k": 3}
            return httpx.Response(
                200,
                json=[
                    {
                        "entry_id": 10,
                        "number": 512,
                        "lang": "ru",
                        "question": "q",
                        "answer": "a",
                        "section": "s",
                        "risk_tier": 1,
                        "needs_review": False,
                        "active": True,
                        "score": 0.9,
                        "vec_score": 0.8,
                        "fts_score": 0.5,
                        "uz_status": "draft",
                    }
                ],
            )
        if request.url.path == "/api/kb/entries/9":
            return httpx.Response(
                200,
                json={
                    "id": 3,
                    "number": 9,
                    "section": "",
                    "question_ru": "q9",
                    "answer_ru": "a9",
                    "question_uz": "",
                    "answer_uz": "",
                    "risk_tier": 2,
                    "needs_review": False,
                    "active": True,
                },
            )
        if request.url.path == "/api/kb/entries/999":
            return httpx.Response(404, json={"detail": "Not found"})
        if request.url.path == "/api/kb/status":
            return httpx.Response(
                200, json={"entries": 624, "speakable": 617, "languages": {"ru": 617, "uz": 0}}
            )
        return httpx.Response(500)

    kb = HttpKB(
        "http://crm:8000/", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    hits = kb.search("как хранить", "ru")
    assert (
        hits[0].number == 512
        and hits[0].entry_id == 10
        and hits[0].score == 0.9
        and hits[0].speakable
    )
    assert hits[0].uz_status == "draft"  # carried through; irrelevant for a ru hit
    q9 = kb.get(9, "ru")
    assert q9.entry_id == 3 and q9.answer == "a9" and q9.speakable
    assert kb.get(999, "ru") is None
    assert kb.has_language("ru") and not kb.has_language("uz")


# ------------------------------------------------------------------ CRM sink
def test_crm_sink_mirrors_session(make_controller):
    posted: list[tuple[str, dict]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/calls/start":
            posted.append((path, json.loads(request.content)))
            return httpx.Response(201, json={"id": 42})
        if path == "/api/calls/42/turns":
            posted.append((path, json.loads(request.content)))
            return httpx.Response(
                201,
                json={"id": 1, "call_id": 42, "idx": 0, "speaker": "agent", "kb_entry_id": None},
            )
        if path == "/api/calls/42/finish":
            form = dict(part.split("=", 1) for part in request.content.decode().split("&"))
            posted.append((path, form))
            return httpx.Response(200, json={"id": 42})
        return httpx.Response(500, text=path)

    config = AgentConfig(lang="ru", endpoints=Endpoints(crm_url="http://crm:8000", crm_token="tok"))
    sink = CRMSink(config, client=httpx.Client(transport=httpx.MockTransport(handler)))
    c = make_controller(config=config, sink=sink)
    s = run_script(c, ["У мужа азооспермия.", "на этот номер"])
    assert sink.call_id == 42
    paths = [p for p, _ in posted]
    assert paths[0] == "/api/calls/start" and paths[-1] == "/api/calls/42/finish"
    assert paths.count("/api/calls/42/turns") == len(s.turns)
    start = posted[0][1]
    assert start["from_number"] == config.caller_number and start["language_detected"] == "ru"
    verdict_turn = next(b for p, b in posted if p.endswith("/turns") and b["kb_entry_id"])
    assert verdict_turn["speaker"] == "agent" and verdict_turn["state"] == "RULES"
    finish = posted[-1][1]
    assert finish["outcome"] == "escalate_human" and finish["escalation_reason"] == "hard_stop"
    assert "escalation_callback_phone" in finish


def test_crm_sink_requires_token():
    with pytest.raises(ValueError):
        CRMSink(AgentConfig(endpoints=Endpoints(crm_url="http://x", crm_token="")))
