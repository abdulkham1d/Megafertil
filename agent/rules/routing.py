"""Routing engine: evaluates agent/rules/routing.yaml on the intake schema.

Pure Python, deterministic, no LLM (CLAUDE.md rule 1). The verdict comes from the
first matching rule; hard-stops are checked first by agent.rules.hard_stops.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from agent.config import ROUTING_YAML
from agent.intake.schema import IntakeFacts

VERDICTS = (
    "ROUTE_ANDROLOGIST",
    "ROUTE_REPRODUCTOLOGIST",
    "RECOMMEND_PRODUCT",
    "ROUTE_DOCTOR_AND_PRODUCT",
    "ESCALATE_HUMAN",
)


SPECIALIST_HINTS = ("andrologist", "reproductologist", "none")


class RuleError(ValueError):
    pass


@dataclass(frozen=True)
class Rule:
    id: str
    priority: int
    verdict: str
    condition: Mapping[str, Any]
    kb: tuple[int, ...] = ()
    requires_complete_intake: bool = False


@dataclass(frozen=True)
class HardStop:
    id: str
    condition: Mapping[str, Any]
    kb: tuple[int, ...] = ()
    enabled: bool = True
    # Which specialist the caller hears about before the callback promise (section 7):
    # andrologist (Q77) | reproductologist (Q78) | none (Q43, "profile specialist").
    specialist_hint: str = "none"


@dataclass(frozen=True)
class RequiredFact:
    key: str
    when_planning: tuple[str, ...] | None = None  # None = always required

    def applies(self, facts: IntakeFacts) -> bool:
        if self.when_planning is None:
            return True
        return facts.planning is not None and facts.planning in self.when_planning


@dataclass(frozen=True)
class RoutingTable:
    hard_stops: tuple[HardStop, ...]
    rules: tuple[Rule, ...]
    required_facts: tuple[RequiredFact, ...]
    min_questions: int
    max_questions: int
    # KB entry spoken as the specialist line per hint (rule 2), e.g. {"andrologist": 77}.
    specialist_lines: Mapping[str, int] = field(default_factory=dict)

    def hard_stop(self, stop_id: str) -> HardStop:
        return next(s for s in self.hard_stops if s.id == stop_id)

    def specialist_line(self, hint: str) -> int:
        return self.specialist_lines[hint]


@dataclass(frozen=True)
class Context:
    facts: IntakeFacts
    hard_stop: bool = False
    intake_incomplete: bool = False


@dataclass(frozen=True)
class Decision:
    verdict: str
    rule_id: str
    kb: tuple[int, ...]
    hard_stop_id: str | None = None
    specialist_hint: str = "none"


# ----------------------------------------------------------------------------- loading
def _condition_of(node: Mapping[str, Any]) -> Mapping[str, Any]:
    """A rule/hard-stop node carries exactly one of: when, any, all."""
    keys = [k for k in ("when", "any", "all") if k in node]
    if len(keys) != 1:
        raise RuleError(f"{node.get('id')}: needs exactly one of when/any/all, got {keys}")
    key = keys[0]
    return node[key] if key == "when" else {key: node[key]}


def load_table(path: Path = ROUTING_YAML) -> RoutingTable:
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    hard_stops = tuple(
        HardStop(
            id=n["id"],
            condition=_condition_of(n),
            kb=tuple(n.get("kb", ())),
            enabled=bool(n.get("enabled", True)),
            specialist_hint=str(n.get("specialist_hint", "none")),
        )
        for n in data["hard_stops"]
    )
    for stop in hard_stops:
        if stop.specialist_hint not in SPECIALIST_HINTS:
            raise RuleError(f"{stop.id}: unknown specialist_hint {stop.specialist_hint!r}")
    lines = {str(k): int(v) for k, v in (data.get("specialist_lines") or {}).items()}
    for hint in SPECIALIST_HINTS:
        if hint not in lines:
            raise RuleError(f"specialist_lines is missing the {hint!r} entry")
    rules = tuple(
        Rule(
            id=n["id"],
            priority=int(n["priority"]),
            verdict=n["verdict"],
            condition=_condition_of(n),
            kb=tuple(n.get("kb", ())),
            requires_complete_intake=bool(n.get("requires_complete_intake", False)),
        )
        for n in data["rules"]
    )
    for r in rules:
        if r.verdict not in VERDICTS:
            raise RuleError(f"{r.id}: unknown verdict {r.verdict}")
    priorities = [r.priority for r in rules]
    if priorities != sorted(priorities) or len(set(priorities)) != len(priorities):
        raise RuleError("rule priorities must be unique and ascending")
    required = tuple(
        RequiredFact(f) if isinstance(f, str) else RequiredFact(f["key"], tuple(f["when_planning"]))
        for f in data["required_facts"]
    )
    for rf in required:
        if rf.key not in IntakeFacts.model_fields:
            raise RuleError(f"required fact {rf.key} is not an IntakeFacts field")
    budget = data["question_budget"]
    return RoutingTable(hard_stops, rules, required, int(budget["min"]), int(budget["max"]), lines)


# --------------------------------------------------------------------------- evaluation
_OPERATORS = frozenset({"eq", "ne", "gt", "ge", "lt", "le", "in", "contains_any", "count_at_least"})


def _compare(value: Any, op: str, target: Any) -> bool:
    if op not in _OPERATORS:
        raise RuleError(f"unknown operator {op!r}")
    if value is None:
        return False
    if op == "eq":
        return value == target
    if op == "ne":
        return value != target
    if op == "gt":
        return value > target
    if op == "ge":
        return value >= target
    if op == "lt":
        return value < target
    if op == "le":
        return value <= target
    if op == "in":
        return value in target
    if op == "contains_any":
        return any(item in value for item in target)
    return list(value).count(target["value"]) >= int(target["n"])  # count_at_least


def evaluate(condition: Mapping[str, Any], ctx: Context) -> bool:
    if "any" in condition:
        return any(evaluate(c, ctx) for c in condition["any"])
    if "all" in condition:
        return all(evaluate(c, ctx) for c in condition["all"])
    if "hard_stop" in condition:
        return ctx.hard_stop == bool(condition["hard_stop"])
    if "intake_incomplete" in condition:
        return ctx.intake_incomplete == bool(condition["intake_incomplete"])
    if "field" in condition:
        field = condition["field"]
        if field not in IntakeFacts.model_fields:
            raise RuleError(f"unknown field {field!r}")
        ops = [k for k in condition if k != "field"]
        if len(ops) != 1:
            raise RuleError(f"condition on {field} needs exactly one operator: {condition}")
        return _compare(getattr(ctx.facts, field), ops[0], condition[ops[0]])
    raise RuleError(f"malformed condition: {condition}")


def missing_facts(table: RoutingTable, facts: IntakeFacts) -> list[str]:
    return [rf.key for rf in table.required_facts if rf.applies(facts) and not facts.known(rf.key)]


def intake_complete(table: RoutingTable, facts: IntakeFacts) -> bool:
    return not missing_facts(table, facts)


def route(
    table: RoutingTable,
    facts: IntakeFacts,
    *,
    hard_stop_id: str | None,
    questions_asked: int,
    nothing_left_to_ask: bool = False,
) -> Decision | None:
    """The verdict for the current facts, or None when the intake must continue.

    Precedence: hard-stop (immediately) > rows in priority order once the minimum
    number of questions was asked > row 7 when the budget is exhausted.
    """
    complete = intake_complete(table, facts)
    exhausted = questions_asked >= table.max_questions
    enough_asked = questions_asked >= table.min_questions or nothing_left_to_ask
    ctx = Context(
        facts=facts,
        hard_stop=hard_stop_id is not None,
        intake_incomplete=exhausted and not complete,
    )
    for rule in sorted(table.rules, key=lambda r: r.priority):
        if rule.condition == {"hard_stop": True}:
            if ctx.hard_stop:
                return hard_stop_decision(table, rule, hard_stop_id)
            continue
        if rule.condition == {"intake_incomplete": True}:
            if ctx.intake_incomplete:
                return Decision(rule.verdict, rule.id, rule.kb)
            continue
        if not enough_asked:
            continue
        if rule.requires_complete_intake and not complete:
            continue
        if evaluate(rule.condition, ctx):
            return Decision(rule.verdict, rule.id, rule.kb)
    return None


def hard_stop_decision(table: RoutingTable, rule: Rule, stop_id: str) -> Decision:
    """ESCALATE_HUMAN for a triggered hard-stop: the KB line and the specialist hint come
    from the hard-stop itself (section 7), not from the row."""
    stop = table.hard_stop(stop_id)
    line = table.specialist_line(stop.specialist_hint)
    return Decision(rule.verdict, rule.id, (line,), stop_id, stop.specialist_hint)


def rule_matches(table: RoutingTable, rule_id: str, facts: IntakeFacts) -> bool:
    """Does a single row's condition hold for these facts? (unit tests per row)"""
    rule = next(r for r in table.rules if r.id == rule_id)
    return evaluate(rule.condition, Context(facts=facts))


def rules_in_order(table: RoutingTable) -> Sequence[Rule]:
    return sorted(table.rules, key=lambda r: r.priority)
