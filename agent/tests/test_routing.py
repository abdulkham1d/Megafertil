"""One test per routing row (CLAUDE.md section 7) plus precedence and the question budget."""

from __future__ import annotations

import pytest

from agent.intake.schema import IntakeFacts, merge
from agent.rules import hard_stops
from agent.rules.routing import (
    RuleError,
    evaluate,
    intake_complete,
    load_table,
    missing_facts,
    route,
    rule_matches,
    rules_in_order,
)

COMPLETE = IntakeFacts(
    planning="both",
    age_female=32,
    age_male=35,
    months_trying=8,
    previous_pregnancies=[],
    diagnoses=[],
    tests_done=[],
    under_care=False,
    ivf_planned=False,
)


def facts(**kw) -> IntakeFacts:
    return COMPLETE.model_copy(update=kw)


def test_table_shape(table):
    assert [r.id for r in rules_in_order(table)] == [
        "hard_stop",
        "andrologist",
        "reproductologist_clinical",
        "reproductologist_history",
        "doctor_and_product",
        "product",
        "intake_incomplete",
    ]
    assert [r.priority for r in rules_in_order(table)] == [1, 2, 3, 4, 5, 6, 7]
    assert (table.min_questions, table.max_questions) == (4, 10)


# ---------------------------------------------------------------- row conditions
def test_row2_andrologist(table):
    assert rule_matches(table, "andrologist", facts(diagnoses=["varicocele_grade_2_3"]))
    assert rule_matches(table, "andrologist", facts(sperm_quality="azoospermia"))
    assert rule_matches(table, "andrologist", facts(acute_pain=True))
    assert not rule_matches(table, "andrologist", facts(diagnoses=["varicocele_grade_1"]))
    assert not rule_matches(table, "andrologist", facts(sperm_quality="reduced"))


def test_row3_reproductologist_clinical(table):
    for d in ("tubal_blockage", "adhesions", "endometriosis_severe", "low_amh"):
        assert rule_matches(table, "reproductologist_clinical", facts(diagnoses=[d]))
    assert rule_matches(table, "reproductologist_clinical", facts(amh=0.15))
    assert not rule_matches(table, "reproductologist_clinical", facts(amh=0.2))
    assert not rule_matches(table, "reproductologist_clinical", facts(diagnoses=["pcos"]))


def test_row4_reproductologist_history(table):
    assert rule_matches(table, "reproductologist_history", facts(months_trying=25))
    assert not rule_matches(table, "reproductologist_history", facts(months_trying=24))
    for d in ("pcos", "endometriosis_mild", "other_female"):
        assert rule_matches(table, "reproductologist_history", facts(diagnoses=[d]))
    assert not rule_matches(table, "reproductologist_history", facts(diagnoses=["other_male"]))


def test_row5_doctor_and_product(table):
    assert rule_matches(table, "doctor_and_product", facts(months_trying=13, tests_done=[]))
    assert not rule_matches(table, "doctor_and_product", facts(months_trying=12, tests_done=[]))
    assert not rule_matches(
        table, "doctor_and_product", facts(months_trying=13, tests_done=["spermogram"])
    )
    # after 35: six months are enough
    assert rule_matches(
        table, "doctor_and_product", facts(months_trying=7, age_female=35, tests_done=[])
    )
    assert not rule_matches(
        table, "doctor_and_product", facts(months_trying=7, age_female=34, tests_done=[])
    )
    assert not rule_matches(
        table, "doctor_and_product", facts(months_trying=6, age_female=40, tests_done=[])
    )


def test_row6_product(table):
    assert rule_matches(table, "product", facts())  # pregravid preparation
    assert rule_matches(table, "product", facts(ivf_planned=True))
    assert rule_matches(table, "product", facts(sperm_quality="reduced"))
    assert not rule_matches(table, "product", IntakeFacts())  # nothing known -> no match


def test_row1_and_row7_are_context_rows(table):
    ctx_rules = {r.id: r.condition for r in table.rules}
    assert ctx_rules["hard_stop"] == {"hard_stop": True}
    assert ctx_rules["intake_incomplete"] == {"intake_incomplete": True}


# ---------------------------------------------------------------- full routing
def test_route_pregravid_product(table):
    d = route(table, facts(), hard_stop_id=None, questions_asked=4)
    assert d and d.verdict == "RECOMMEND_PRODUCT" and d.kb == (79,)


def test_route_precedence_hard_stop_first(table):
    d = route(
        table, facts(diagnoses=["tubal_blockage"]), hard_stop_id="tubal_blockage", questions_asked=0
    )
    assert (
        d
        and d.verdict == "ESCALATE_HUMAN"
        and d.rule_id == "hard_stop"
        and d.hard_stop_id == "tubal_blockage"
    )


def test_route_row3_is_shadowed_by_hard_stops(table):
    """Row 3's conditions are all hard-stops (section 7); with hard-stops active the
    verdict is ESCALATE_HUMAN, never ROUTE_REPRODUCTOLOGIST. Documented in DECISIONS."""
    f = facts(diagnoses=["tubal_blockage"])
    stop = hard_stops.triggered(table, f)
    assert stop is not None and stop.id == "tubal_blockage"
    d = route(table, f, hard_stop_id=stop.id, questions_asked=4)
    assert d.verdict == "ESCALATE_HUMAN"


def test_route_waits_for_minimum_questions(table):
    f = facts(diagnoses=["varicocele_grade_2_3"])
    assert route(table, f, hard_stop_id=None, questions_asked=3) is None
    assert route(table, f, hard_stop_id=None, questions_asked=4).verdict == "ROUTE_ANDROLOGIST"
    assert (
        route(table, f, hard_stop_id=None, questions_asked=0, nothing_left_to_ask=True).verdict
        == "ROUTE_ANDROLOGIST"
    )


def test_route_rows_5_6_need_complete_intake(table):
    partial = IntakeFacts(planning="both", months_trying=13, tests_done=[])
    assert route(table, partial, hard_stop_id=None, questions_asked=5) is None
    assert missing_facts(table, partial) == [
        "age_female",
        "previous_pregnancies",
        "diagnoses",
        "under_care",
        "ivf_planned",
    ]
    assert (
        route(table, facts(months_trying=13), hard_stop_id=None, questions_asked=5).verdict
        == "ROUTE_DOCTOR_AND_PRODUCT"
    )


def test_route_budget_exhausted(table):
    d = route(table, IntakeFacts(planning="both"), hard_stop_id=None, questions_asked=10)
    assert d and d.verdict == "ESCALATE_HUMAN" and d.rule_id == "intake_incomplete"
    assert route(table, IntakeFacts(planning="both"), hard_stop_id=None, questions_asked=9) is None


def test_required_facts_depend_on_planning(table):
    assert "age_male" in missing_facts(table, IntakeFacts(planning="male"))
    assert "age_female" not in missing_facts(table, IntakeFacts(planning="male"))
    assert "previous_pregnancies" not in missing_facts(table, IntakeFacts(planning="male"))
    assert intake_complete(table, facts())
    assert not intake_complete(table, IntakeFacts())


# ---------------------------------------------------------------- DSL and schema
def test_evaluate_operators():
    from agent.rules.routing import Context

    ctx = Context(
        facts=facts(
            months_trying=13,
            diagnoses=["pcos", "other_female"],
            previous_pregnancies=["miscarriage", "miscarriage"],
        )
    )
    assert evaluate({"field": "months_trying", "ge": 13}, ctx)
    assert evaluate({"field": "months_trying", "le": 13}, ctx)
    assert evaluate({"field": "months_trying", "ne": 12}, ctx)
    assert evaluate({"field": "planning", "in": ["both"]}, ctx)
    assert evaluate(
        {"field": "previous_pregnancies", "count_at_least": {"value": "miscarriage", "n": 2}}, ctx
    )
    assert not evaluate({"field": "amh", "lt": 0.2}, ctx)  # unknown never matches
    with pytest.raises(RuleError):
        evaluate({"field": "nope", "eq": 1}, ctx)
    with pytest.raises(RuleError):
        evaluate({"field": "amh", "between": 1}, ctx)
    with pytest.raises(RuleError):
        evaluate({"bogus": 1}, ctx)


def test_load_table_rejects_bad_files(tmp_path):
    bad = tmp_path / "r.yaml"
    bad.write_text(
        "hard_stops: []\nrules:\n  - {id: a, priority: 2, verdict: RECOMMEND_PRODUCT, when: {field: planning, eq: both}}\n"
        "  - {id: b, priority: 1, verdict: RECOMMEND_PRODUCT, when: {field: planning, eq: both}}\n"
        "required_facts: [planning]\nquestion_budget: {min: 4, max: 10}\n",
        encoding="utf-8",
    )
    with pytest.raises(RuleError):
        load_table(bad)


def test_merge_semantics():
    a = IntakeFacts(tests_done=["spermogram"], months_trying=8)
    b = IntakeFacts(tests_done=["ultrasound"], months_trying=9, diagnoses=[])
    m = merge(a, b)
    assert (
        m.tests_done == ["spermogram", "ultrasound"] and m.months_trying == 9 and m.diagnoses == []
    )
    assert merge(m, IntakeFacts(tests_done=[])).tests_done == ["spermogram", "ultrasound"]
    assert merge(IntakeFacts(), IntakeFacts()).planning is None


def test_reconcile_rules_own_recognised_slots_and_llm_fills_only_pending():
    from agent.intake.schema import reconcile

    llm = IntakeFacts(
        planning="female", age_female=32, tests_done=[], under_care=True, months_trying=18
    )
    rules = IntakeFacts(planning="both", age_female=32, age_male=35, months_trying=18)
    out = reconcile(llm, rules, pending=None)  # free-form opening utterance
    assert out.planning == "both" and out.age_male == 35 and out.months_trying == 18
    assert out.tests_done is None and out.under_care is None
    # the slot the agent asked about may be answered with a bare "none"/"no" by the LLM
    assert (
        reconcile(IntakeFacts(tests_done=[]), IntakeFacts(), pending="tests_done").tests_done == []
    )
    assert (
        reconcile(IntakeFacts(under_care=False), IntakeFacts(), pending="under_care").under_care
        is False
    )
    # ...but with a pending question the LLM cannot touch other slots
    drift = reconcile(
        IntakeFacts(planning="female", previous_pregnancies=[]),
        IntakeFacts(),
        pending="previous_pregnancies",
    )
    assert drift.planning is None and drift.previous_pregnancies == []
    # rules' explicit "none" beats an LLM list (no union): "диагнозов не ставили"
    out = reconcile(
        IntakeFacts(diagnoses=["pcos", "tubal_blockage"]),
        IntakeFacts(diagnoses=[]),
        pending="diagnoses",
    )
    assert out.diagnoses == []
    # an implausible pile of diagnoses is rejected even on the opening utterance
    out = reconcile(
        IntakeFacts(diagnoses=["pcos", "tubal_blockage", "adhesions"]), IntakeFacts(), pending=None
    )
    assert out.diagnoses is None
    # positive LLM content on the opening utterance is kept when rules saw nothing
    out = reconcile(IntakeFacts(diagnoses=["pcos"], amh=1.2), IntakeFacts(), pending=None)
    assert out.diagnoses == ["pcos"] and out.amh == 1.2
