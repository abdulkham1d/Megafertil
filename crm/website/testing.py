"""The free test engine: validate the YAML definition, turn answers into intake facts,
ask the agent's routing table for the verdict, and build the result the site shows.

The verdict is `agent.rules` (routing.yaml + hard_stops) — the same code and table the
voice agent uses (CLAUDE.md rule 1). Nothing here decides medical fit.

Audience branching (B2-1) is data too: a question's `show_if` lists conditions on EARLIER
answers, and the server decides what is visible. Answers to hidden questions are kept but
never reach the intake facts, so a hidden question counts as not asked. Which questions
are hidden for whom is the client's signed table (docs/TEST_BRANCHING_TABLE.md), never a
developer's choice.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import yaml
from django.conf import settings
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agent.intake.schema import IntakeFacts
from agent.rules import hard_stops
from agent.rules.routing import RoutingTable, load_table, route
from kb.models import KBEntry
from website.models import TestDefinition
from website.public_content import NO_GUARANTEE_KB, publishable

DEFINITION_PATH = Path(__file__).resolve().parent / "test_definition.yaml"
QUESTIONS_ASKED = 15  # rule 10: the whole test counts as the question budget
PLANNING = "planning"  # the audience question text_by_planning keys on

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


class Condition(BaseModel):
    """One `show_if` entry: holds when `question` is visible and was answered with one of
    the option keys in `in`."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    question: str
    in_: list[str] = Field(alias="in", min_length=1)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str
    text: Text
    help: Text | None = None
    lifestyle: bool = False
    options: list[Option] = Field(min_length=2)
    # every condition must hold; empty = always asked (definition v1 behaviour)
    show_if: list[Condition] = Field(default_factory=list)
    # the question worded for the audience: `planning` option key -> text; a key that is
    # absent uses `text`. Needs the client's approved uz and ru wording (rule 11): empty
    # in every question of definition v2.
    text_by_planning: dict[str, Text] = Field(default_factory=dict)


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
    no_guarantee_kb: int = NO_GUARANTEE_KB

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
    _check_keys_and_show_if(definition)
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


def _check_keys_and_show_if(definition: Definition) -> None:
    """Keys are unique, and every condition names an EARLIER question and option keys it
    has: visibility is then decided in one pass, in order, and can never loop."""
    earlier: dict[str, Question] = {}
    for question in definition.questions:
        if question.key in earlier:
            raise DefinitionError(f"duplicate question key {question.key}")
        option_keys = [o.key for o in question.options]
        if len(set(option_keys)) != len(option_keys):
            raise DefinitionError(f"{question.key}: duplicate option key")
        for condition in question.show_if:
            target = earlier.get(condition.question)
            if target is None:
                known = definition.question(condition.question) is not None
                what = "is not an earlier question" if known else "is an unknown question"
                raise DefinitionError(f"{question.key}: show_if {condition.question!r} {what}")
            missing = sorted(set(condition.in_) - {o.key for o in target.options})
            if missing:
                raise DefinitionError(
                    f"{question.key}: show_if {condition.question!r} has no option {missing}"
                )
        _check_text_by_planning(question, earlier)
        earlier[question.key] = question


def _check_text_by_planning(question: Question, earlier: dict[str, Question]) -> None:
    """Keys are options of an EARLIER `planning` question; every variant has uz and ru."""
    if not question.text_by_planning:
        return
    planning = earlier.get(PLANNING)
    if planning is None:
        raise DefinitionError(f"{question.key}: text_by_planning needs an earlier {PLANNING!r}")
    unknown = sorted(set(question.text_by_planning) - {o.key for o in planning.options})
    if unknown:
        raise DefinitionError(
            f"{question.key}: text_by_planning has no {PLANNING} option {unknown}"
        )
    for key, text in question.text_by_planning.items():
        if not (text.uz.strip() and text.ru.strip()):
            raise DefinitionError(f"{question.key}: text_by_planning {key!r} needs uz and ru")


def checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def seed_definition() -> TestDefinition:
    """Create the draft row from the repo file once (idempotent): any stored row, approved
    or not, means there is nothing to seed. Later versions arrive through
    `manage.py load_test_definition`."""
    existing = TestDefinition.current()
    if existing is not None:
        return existing
    text = DEFINITION_PATH.read_text(encoding="utf-8")
    definition = parse_definition(text)
    return TestDefinition.objects.create(version=definition.version, yaml_text=text)


@dataclass(frozen=True)
class Current:
    row: TestDefinition
    definition: Definition

    @property
    def approved(self) -> bool:
        return self.row.approved


def current_definition(*, preview: bool | None = None) -> Current:
    """The definition the public site serves: the newest APPROVED row, so a new draft never
    replaces the approved test; with WEBSITE_TEST_PREVIEW the newest row of any state.
    When nothing is servable the newest row (seeded from the repo file into an empty
    table) comes back unapproved and the site says the test is not available yet."""
    if preview is None:
        preview = settings.WEBSITE_TEST_PREVIEW
    row = TestDefinition.current(approved_only=not preview) or seed_definition()
    return Current(row, parse_definition(row.yaml_text))


def started_definition(definition_checksum: str) -> Current:
    """The definition a test session started on, while a row with that text still exists:
    a new version or an approval mid-test never changes the questions or the scoring under
    a visitor. Once that text is gone (edited in place or deleted), the served one."""
    row = (
        TestDefinition.objects.filter(checksum=definition_checksum)
        .order_by("-version", "-pk")
        .first()
        if definition_checksum
        else None
    )
    if row is None:
        return current_definition()
    return Current(row, parse_definition(row.yaml_text))


def public_questions(definition: Definition, lang: Lang) -> list[dict]:
    return [
        {
            "key": q.key,
            "text": getattr(q.text, lang),
            "help": getattr(q.help, lang) if q.help else "",
            "options": [{"key": o.key, "label": getattr(o.label, lang)} for o in q.options],
            "show_if": [{"question": c.question, "in": list(c.in_)} for c in q.show_if],
            "text_by_planning": {k: getattr(t, lang) for k, t in q.text_by_planning.items()},
        }
        for q in definition.questions
    ]


def visible_questions(definition: Definition, answers: Mapping[str, str]) -> list[Question]:
    """The questions this visitor is asked, in order. A question is shown when every
    condition of its `show_if` holds: the question named is shown and was answered with one
    of the listed options. A condition on a hidden or unanswered question never holds."""
    shown: set[str] = set()
    visible: list[Question] = []
    for question in definition.questions:
        if all(c.question in shown and answers.get(c.question) in c.in_ for c in question.show_if):
            shown.add(question.key)
            visible.append(question)
    return visible


def visible_answers(definition: Definition, answers: Mapping[str, str]) -> dict[str, str]:
    """The answers to shown questions. An answer to a question that is hidden now (the
    visitor went back and changed an earlier answer) stays stored but is never scored."""
    shown = {q.key for q in visible_questions(definition, answers)}
    return {key: value for key, value in answers.items() if key in shown}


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
    definition: Definition, answers: Mapping[str, str]
) -> tuple[IntakeFacts, dict[str, str], list[str]]:
    """Merge the chosen options' facts (later questions override earlier ones for the
    same key; list facts are unioned). Lifestyle answers are kept aside, unscored. Only
    visible questions count: a hidden one is treated as not asked."""
    scored = visible_answers(definition, answers)
    merged: dict[str, Any] = {}
    lifestyle: dict[str, str] = {}
    unknown: list[str] = []
    for question in definition.questions:
        answer = scored.get(question.key)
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


def evaluate(definition: Definition, answers: Mapping[str, str]) -> Outcome:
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
    for product results, and the CTA kind. Only entries the public site may show are
    used, even when routing points at others (rule 7: never a flagged entry, never a
    clinical claim the client has not approved — `public_content.publishable`). Uzbek
    falls back to the definition's draft line when no KB entry has an approved Uzbek
    text (rule 11). A product result whose no-guarantee line cannot be shown gets the
    consult CTA (rule 8)."""
    spec = definition.results[verdict]
    no_guarantee_kb = definition.no_guarantee_kb
    entries = {e.number: e for e in KBEntry.objects.filter(number__in=[*kb, no_guarantee_kb])}

    def shown(number: int) -> str:
        entry = entries.get(number)
        if entry is None or not publishable(entry, lang, no_guarantee_kb=no_guarantee_kb):
            return ""
        return getattr(entry, f"answer_{lang}")

    paragraphs = [text for text in map(shown, kb) if text]
    if not paragraphs and lang == "uz":
        paragraphs.append(spec.uz)
    no_guarantee = shown(no_guarantee_kb) if spec.cta == "product" else ""
    cta = spec.cta
    # Rule 8: no product close without the no-guarantee line. Until Q9 is shown in this
    # language (approved Uzbek text, not flagged) the result offers a consultation.
    if spec.cta == "product" and not no_guarantee:
        cta = "consult"
    return {
        "result_key": spec.key,
        "cta": cta,
        "title": getattr(spec.title, lang),
        "paragraphs": paragraphs,
        "no_guarantee": no_guarantee,
        "kb": list(kb),
    }
