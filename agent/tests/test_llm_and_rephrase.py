"""structured() retry/escalate path, the three backends (HTTP mocked), rephrase post-check."""

from __future__ import annotations

import json

import httpx
import pytest
from pydantic import BaseModel

from agent.kb import KBHit
from agent.llm import get_backend
from agent.llm.base import LLMError, LLMOutputError, extract_json, structured
from agent.llm.fake import FakeBackend
from agent.llm.ollama import OllamaBackend
from agent.llm.prompts import IntentOut, RephraseOut, extract_prompt, intent_prompt, rephrase_prompt
from agent.llm.vllm import VLLMBackend
from agent.rephrase import check_rephrase, rephrase


class Out(BaseModel):
    value: int


def hit(answer: str, needs_review: bool = False) -> KBHit:
    return KBHit(
        entry_id=511,
        number=511,
        lang="ru",
        question="q",
        answer=answer,
        section="",
        risk_tier=1,
        needs_review=needs_review,
        active=True,
        score=1.0,
    )


# ------------------------------------------------------------------ base
def test_extract_json_tolerates_fences_and_chatter():
    assert extract_json('Sure! ```json\n{"a": 1}\n```') == '{"a": 1}'
    assert extract_json('prefix {"a": {"b": 2}} suffix') == '{"a": {"b": 2}}'
    assert extract_json("no json here") == "no json here"


def test_structured_retries_once_then_raises():
    backend = FakeBackend(scripted=["not json", '{"value": "x"}'])
    with pytest.raises(LLMOutputError):
        structured(backend, system="s", user="u", schema=Out, retries=1)
    assert len(backend.calls) == 2
    assert "previous output was not valid" in backend.calls[1]["user"]


def test_structured_recovers_on_retry():
    backend = FakeBackend(scripted=["garbage", '{"value": 7}'])
    assert structured(backend, system="s", user="u", schema=Out, retries=1).value == 7


def test_structured_no_retry_when_first_is_valid():
    backend = FakeBackend(scripted=['{"value": 1}'])
    assert structured(backend, system="s", user="u", schema=Out).value == 1
    assert len(backend.calls) == 1


# ------------------------------------------------------------------ fake backend
def test_fake_backend_roles():
    backend = FakeBackend()
    system, user = intent_prompt("Сколько капсул в упаковке?", "ru", "QA", "")
    assert json.loads(
        backend.generate(system=system, user=user, json_schema=IntentOut.model_json_schema())
    ) == {"intent": "product_question"}
    system, user = extract_prompt("Нет", "ru", "[under_care] Наблюдаетесь ли вы у врача?")
    from agent.intake.schema import IntakeFacts

    facts = IntakeFacts.model_validate_json(
        backend.generate(system=system, user=user, json_schema=IntakeFacts.model_json_schema())
    )
    assert facts.under_care is False
    system, user = rephrase_prompt("Ответ из базы.", "ru")
    assert json.loads(
        backend.generate(system=system, user=user, json_schema=RephraseOut.model_json_schema())
    ) == {"text": "Ответ из базы."}
    assert backend.generate(system="x", user="y", json_schema={"title": "Unknown"}) == "{}"


def test_get_backend_names():
    assert get_backend("fake").name == "fake"
    with pytest.raises(ValueError):
        get_backend("gpt")


# ------------------------------------------------------------------ HTTP backends
def _mock_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_ollama_backend_request_and_response():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200, json={"message": {"role": "assistant", "content": '{"intent": "goodbye"}'}}
        )

    backend = OllamaBackend(
        url="http://ollama:11434", model="qwen3.5:0.8b", client=_mock_client(handler)
    )
    out = backend.generate(system="s", user="u", json_schema=IntentOut.model_json_schema())
    assert out == '{"intent": "goodbye"}'
    assert seen["url"] == "http://ollama:11434/api/chat"
    assert seen["body"]["model"] == "qwen3.5:0.8b" and seen["body"]["think"] is False
    assert seen["body"]["format"]["title"] == "IntentOut" and seen["body"]["stream"] is False


def test_ollama_backend_errors():
    backend = OllamaBackend(client=_mock_client(lambda r: httpx.Response(500, text="boom")))
    with pytest.raises(LLMError):
        backend.generate(system="s", user="u")
    backend = OllamaBackend(client=_mock_client(lambda r: httpx.Response(200, json={"weird": 1})))
    with pytest.raises(LLMError):
        backend.generate(system="s", user="u")


def test_vllm_backend_request_and_response():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"text": "ok"}'}}]})

    backend = VLLMBackend(
        url="http://vllm:8001/v1",
        model="Qwen/Qwen3.5-9B",
        api_key="k",
        client=_mock_client(handler),
    )
    assert (
        backend.generate(system="s", user="u", json_schema=RephraseOut.model_json_schema())
        == '{"text": "ok"}'
    )
    assert seen["url"] == "http://vllm:8001/v1/chat/completions" and seen["auth"] == "Bearer k"
    assert seen["body"]["response_format"]["type"] == "json_schema"
    assert seen["body"]["response_format"]["json_schema"]["name"] == "RephraseOut"


def test_vllm_backend_errors():
    backend = VLLMBackend(client=_mock_client(lambda r: httpx.Response(503)))
    with pytest.raises(LLMError):
        backend.generate(system="s", user="u")
    backend = VLLMBackend(client=_mock_client(lambda r: httpx.Response(200, json={"choices": []})))
    with pytest.raises(LLMError):
        backend.generate(system="s", user="u")


# ------------------------------------------------------------------ rephrase
SOURCE = "Один комплект из 180 капсул рассчитан ровно на 30 дней приема. На 3-месячный курс требуется 3 упаковки на человека."


def test_check_rephrase_accepts_faithful_rewording():
    assert (
        check_rephrase(
            SOURCE,
            "Одной упаковки из 180 капсул хватает ровно на 30 дней. На курс в 3 месяца нужно 3 упаковки на человека.",
            "ru",
        )
        is None
    )


@pytest.mark.parametrize(
    ("candidate", "reason"),
    [
        ("Упаковки хватает на 30 дней, эффективность 95%.", "percentage"),
        ("Упаковки из 180 капсул хватает на 45 дней.", "numbers"),
        ("Упаковки хватает на 30 дней, и мы гарантируем результат.", "guarantee"),
        (
            "Наш препарат улучшает настроение, укрепляет иммунитет и продлевает молодость всем пациентам клиники.",
            "new content",
        ),
        ("", "empty"),
    ],
)
def test_check_rephrase_rejects(candidate, reason):
    got = check_rephrase(SOURCE, candidate, "ru")
    assert got is not None and reason.split()[0] in got


def test_check_rephrase_allows_guarantee_word_when_source_has_it():
    q9 = "Ни один честный специалист не даёт 100% гарантии, но мы максимализируем ваши шансы на успех."
    assert (
        check_rephrase(
            q9,
            "Честный специалист не даёт 100% гарантии, но мы максимально повышаем ваши шансы.",
            "ru",
        )
        is None
    )


def test_rephrase_falls_back_to_verbatim():
    assert rephrase(hit(SOURCE), "ru", None).text == SOURCE
    bad = FakeBackend(
        scripted=[
            json.dumps({"text": "Хватает на 45 дней."}),
            json.dumps({"text": "Хватает на 45 дней."}),
        ]
    )
    result = rephrase(hit(SOURCE), "ru", bad)
    assert result.text == SOURCE and not result.used_llm and "numbers" in result.rejected_reason
    broken = FakeBackend(scripted=["nope", "nope"])
    assert rephrase(hit(SOURCE), "ru", broken).rejected_reason.startswith("llm error")
    good = FakeBackend()
    assert rephrase(hit(SOURCE), "ru", good).used_llm


def test_rephrase_refuses_needs_review():
    with pytest.raises(ValueError):
        rephrase(hit("x", needs_review=True), "ru", None)
