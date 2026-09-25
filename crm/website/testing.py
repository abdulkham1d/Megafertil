"""The free test engine: validate the YAML definition, turn answers into intake facts,
ask the agent's routing table for the verdict, and build the result the site shows.

The verdict is `agent.rules` (routing.yaml + hard_stops) — the same code and table the
voice agent uses (CLAUDE.md rule 1). Nothing here decides medical fit.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agent.intake.schema import IntakeFacts
from agent.rules import hard_stops
from agent.rules.routing import RoutingTable, load_table, route
from kb.models import KBEntry
from website.models import TestDefinition

DEFINITION_PATH = Path(__file__).resolve().parent / "test_definition.yaml"
QUESTIONS_ASKED = 15  # rule 10: the whole test counts as the question budget

Lang = Literal["uz", "ru"]
Cta = Literal["product", "specialist", "consult"]


class Text(BaseModel):
    model_config = ConfigDict(extra="forbid")
    uz: str
    ru: str


class Option(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str
    label: Text
    facts: dict[str, Any] = Field(default_factory=dict)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str
    text: Text
    help: Text | None = None
    lifestyle: bool = False
    options: list[Option] = Field(min_length=2)


class ResultSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str
    cta: Cta
    title: Text
    uz: str


class Definition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    name: Text
    questions: list[Question] = Field(min_length=1)
    results: dict[str, ResultSpec]
    no_guarantee_kb: int = 9

    def question(self, key: str) -> Question | None:
        return next((q for q in self.questions if q.key == key), None)


class DefinitionError(ValueError):
    pass


def parse_definition(text: str) -> Definition:
    try:
        data = yaml.safe_load(text)
        definition = Definition.model_validate(data)
    except (yaml.YAMLError, ValidationError) as exc:
        raise DefinitionError(str(exc)) from exc
    for question in definition.questions:
        for option in question.options:
            if option.facts:
                try:
                    IntakeFacts.model_validate(option.facts)
                except ValidationError as exc:
                    raise DefinitionError(f"{question.key}/{option.key}: {exc}") from exc
    for verdict in (
        "RECOMMEND_PRODUCT",
        "ROUTE_DOCTOR_AND_PRODUCT",
        "ROUTE_ANDROLOGIST",
        "ROUTE_REPRODUCTOLOGIST",
        "ESCALATE_HUMAN",
    ):
        if verdict not in definition.results:
            raise DefinitionError(f"results: missing {verdict}")
    return definition


def checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def seed_definition() -> TestDefinition:
    """Create the draft row from the repo file once (idempotent)."""
    existing = TestDefinition.current()
    if existing is not None:
        return existing
    text = DEFINITION_PATH.read_text(encoding="utf-8")
    parse_definition(text)
    return TestDefinition.objects.create(version=1, yaml_text=text)


@dataclass(frozen=True)
class Current:
    row: TestDefinition
    definition: Definition

    @property
    def approved(self) -> bool:
        return self.row.approved


def current_definition() -> Current | None:
    row = TestDefinition.current()
    if row is None:
        row = seed_definition()
    return Current(row, parse_definition(row.yaml_text))


def public_questions(definition: Definition, lang: Lang) -> list[dict]:
    return [
        {
            "key": q.key,
            "text": getattr(q.text, lang),
            "help": getattr(q.help, lang) if q.help else "",
            "options": [{"key": o.key, "label": getattr(o.label, lang)} for o in q.options],
        }
        for q in definition.questions
    ]


@dataclass(frozen=True)
class Outcome:
    facts: dict[str, Any]
    lifestyle: dict[str, str]
    verdict: str
    rule_id: str
    kb: tuple[int, ...]
    hard_stop_id: str | None
    result_key: str
    cta: str
    unknown_answers: tuple[str, ...] = field(default_factory=tuple)


_TABLE: RoutingTable | None = None


def routing_table() -> RoutingTable:
    global _TABLE
    if _TABLE is None:
        _TABLE = load_table()
    return _TABLE


def facts_from_answers(
    definition: Definition, answers: dict[str, str]
) -> tuple[IntakeFacts, dict[str, str], list[str]]:
    """Merge the chosen options' facts (later questions override earlier ones for the
    same key; list facts are unioned). Lifestyle answers are kept aside, unscored."""
    merged: dict[str, Any] = {}
    lifestyle: dict[str, str] = {}
    unknown: list[str] = []
    for question in definition.questions:
        answer = answers.get(question.key)
        if answer is None:
            continue
        option = next((o for o in question.options if o.key == answer), None)
        if option is None:
            unknown.append(question.key)
            continue
        if question.lifestyle:
            lifestyle[question.key] = option.key
            continue
        for key, value in option.facts.items():
            if isinstance(value, list) and isinstance(merged.get(key), list):
                merged[key] = sorted(set(merged[key]) | set(value))
            else:
                merged[key] = value
    return IntakeFacts.model_validate(merged), lifestyle, unknown


def evaluate(definition: Definition, answers: dict[str, str]) -> Outcome:
    facts, lifestyle, unknown = facts_from_answers(definition, answers)
    table = routing_table()
    stop = hard_stops.triggered(table, facts)
    decision = route(
        table,
        facts,
        hard_stop_id=stop.id if stop else None,
        questions_asked=QUESTIONS_ASKED,
        nothing_left_to_ask=True,
    )
    if decision is None:  # cannot happen with the budget exhausted, but never guess
        decision_verdict, rule_id, kb, stop_id = "ESCALATE_HUMAN", "intake_incomplete", (43,), None
    else:
        decision_verdict, rule_id, kb, stop_id = (
            decision.verdict,
            decision.rule_id,
            decision.kb,
            decision.hard_stop_id,
        )
    spec = definition.results[decision_verdict]
    return Outcome(
        facts=facts.model_dump(exclude_none=True),
        lifestyle=lifestyle,
        verdict=decision_verdict,
        rule_id=rule_id,
        kb=tuple(kb),
        hard_stop_id=stop_id,
        result_key=spec.key,
        cta=spec.cta,
        unknown_answers=tuple(unknown),
    )


def result_payload(definition: Definition, verdict: str, kb: tuple[int, ...], lang: Lang) -> dict:
    """What the site shows: the title, the KB texts (verbatim), the no-guarantee line
    for product results, and the CTA kind. Uzbek falls back to the definition's draft
    line when the KB entry has no approved Uzbek text (rule 11). A product result whose
    no-guarantee line cannot be shown gets the consult CTA (rule 8)."""
    spec = definition.results[verdict]
    entries = {
        e.number: e
        for e in KBEntry.objects.filter(number__in=[*kb, definition.no_guarantee_kb], active=True)
    }
    paragraphs: list[str] = []
    for number in kb:
        entry = entries.get(number)
        if entry is None or entry.needs_review:
            continue
        text = (
            entry.answer_ru
            if lang == "ru"
            else (entry.answer_uz if entry.speakable_in("uz") else "")
        )
        if text:
            paragraphs.append(text)
    if not paragraphs and lang == "uz":
        paragraphs.append(spec.uz)
    no_guarantee = ""
    cta = spec.cta
    if spec.cta == "product":
        entry = entries.get(definition.no_guarantee_kb)
        if entry is not None:
            no_guarantee = (
                entry.answer_ru
                if lang == "ru"
                else (entry.answer_uz if entry.speakable_in("uz") else "")
            )
        # Rule 8: no product close without the no-guarantee line. Until Q9 is approved in
        # this language the result offers a consultation instead of an order.
        if not no_guarantee:
            cta = "consult"
    return {
        "result_key": spec.key,
        "cta": cta,
        "title": getattr(spec.title, lang),
        "paragraphs": paragraphs,
        "no_guarantee": no_guarantee,
        "kb": list(kb),
    }
