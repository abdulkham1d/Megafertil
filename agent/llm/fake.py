"""Deterministic backend for tests and offline runs.

It plays the LLM's three roles with rules from the language pack:
- intent: keyword classes (request_human > goodbye > off_topic > small_talk > question > facts)
- intake extraction: agent.intake.rule_extract
- rephrase: returns the approved answer verbatim (the safest possible rephrase)

`scripted` lets a test inject raw outputs (e.g. invalid JSON) to exercise the
retry-then-escalate path in agent.llm.base.structured.
"""

from __future__ import annotations

import json
import re

from agent.intake.rule_extract import rule_extract
from agent.lang import get_pack

_UTTERANCE_RE = re.compile(r'Caller said: "(.*)"\s*$', re.DOTALL)
_PENDING_RE = re.compile(r"The agent's last question \(may be empty\): (.*)")
_PENDING_KEY_RE = re.compile(r"^\[(\w+)\]")
_ANSWER_RE = re.compile(r'Approved answer: "(.*)"\s*$', re.DOTALL)
_LANG_RE = re.compile(r"speak (\w+)")
_LANG_CODES = {"Russian": "ru", "Uzbek": "uz"}


def _lang_of(system: str) -> str:
    m = _LANG_RE.search(system)
    return _LANG_CODES.get(m.group(1), "ru") if m else "ru"


def _pending_key(user: str) -> str | None:
    m = _PENDING_RE.search(user)
    if not m:
        return None
    key = _PENDING_KEY_RE.match(m.group(1).strip())
    return key.group(1) if key else None


def classify_intent(utterance: str, lang: str) -> str:
    lx = get_pack(lang).lexicon
    text = utterance.strip()
    lowered = text.lower()
    if lx.request_human.search(lowered):
        return "request_human"
    if lx.goodbye.search(lowered):
        return "goodbye"
    if lx.off_topic.search(lowered):
        return "off_topic"
    if lx.small_talk.search(lowered):
        return "small_talk"
    is_question = bool(lx.question_marker.search(lowered))
    if is_question:
        facts = rule_extract(text, lang)
        has_facts = any(v is not None for v in facts.model_dump().values())
        if lx.product_terms.search(lowered) or not has_facts:
            return "product_question"
    return "intake_answer"


class FakeBackend:
    name = "fake"

    def __init__(self, scripted: list[str] | None = None):
        self.scripted = list(scripted or [])
        self.calls: list[dict] = []

    def generate(
        self,
        *,
        system: str,
        user: str,
        json_schema: dict | None = None,
        temperature: float = 0.0,
        max_tokens: int = 512,
    ) -> str:
        self.calls.append(
            {"system": system, "user": user, "schema": (json_schema or {}).get("title")}
        )
        if self.scripted:
            return self.scripted.pop(0)
        title = (json_schema or {}).get("title", "")
        lang = _lang_of(system)
        if title == "IntentOut":
            utterance = _UTTERANCE_RE.search(user)
            return json.dumps(
                {"intent": classify_intent(utterance.group(1) if utterance else "", lang)}
            )
        if title == "IntakeFacts":
            utterance = _UTTERANCE_RE.search(user)
            facts = rule_extract(utterance.group(1) if utterance else "", lang, _pending_key(user))
            return facts.model_dump_json(exclude_none=True)
        if title == "RephraseOut":
            answer = _ANSWER_RE.search(user)
            return json.dumps({"text": answer.group(1) if answer else ""}, ensure_ascii=False)
        return "{}"
