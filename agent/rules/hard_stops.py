"""Hard-stop detection (CLAUDE.md section 7): evaluated on every caller turn, before any
routing row. A match means: stop selling, specialist line, callback, ESCALATE_HUMAN."""

from __future__ import annotations

from agent.intake.schema import IntakeFacts
from agent.rules.routing import Context, HardStop, RoutingTable, evaluate


def triggered(table: RoutingTable, facts: IntakeFacts) -> HardStop | None:
    """First enabled hard-stop whose condition holds, in table order."""
    ctx = Context(facts=facts)
    for stop in table.hard_stops:
        if stop.enabled and evaluate(stop.condition, ctx):
            return stop
    return None


def hard_stop_matches(table: RoutingTable, stop_id: str, facts: IntakeFacts) -> bool:
    """A single hard-stop's condition, ignoring `enabled` (unit tests per hard-stop)."""
    return evaluate(table.hard_stop(stop_id).condition, Context(facts=facts))


def specialist_hint(table: RoutingTable, stop_id: str) -> str:
    """andrologist | reproductologist | none — who the caller is told to see (section 7)."""
    return table.hard_stop(stop_id).specialist_hint
