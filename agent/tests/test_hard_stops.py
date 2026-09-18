"""One test per hard-stop (CLAUDE.md section 7), including the disabled proposed one."""

from __future__ import annotations

import pytest

from agent.intake.schema import IntakeFacts
from agent.rules.hard_stops import hard_stop_matches, triggered

CASES = [
    ("azoospermia", IntakeFacts(sperm_quality="azoospermia"), IntakeFacts(sperm_quality="reduced")),
    ("tubal_blockage", IntakeFacts(diagnoses=["tubal_blockage"]), IntakeFacts(diagnoses=["pcos"])),
    ("tubal_blockage", IntakeFacts(diagnoses=["adhesions"]), IntakeFacts(diagnoses=[])),
    ("low_amh", IntakeFacts(amh=0.19), IntakeFacts(amh=0.2)),
    ("low_amh", IntakeFacts(diagnoses=["low_amh"]), IntakeFacts(diagnoses=["other_female"])),
    (
        "severe_endometriosis",
        IntakeFacts(diagnoses=["endometriosis_severe"]),
        IntakeFacts(diagnoses=["endometriosis_mild"]),
    ),
    ("acute_pain", IntakeFacts(acute_pain=True), IntakeFacts(acute_pain=False)),
    ("pregnant", IntakeFacts(pregnant=True), IntakeFacts(pregnant=False)),
    ("under_18", IntakeFacts(age_female=17), IntakeFacts(age_female=18)),
    ("under_18", IntakeFacts(age_male=16), IntakeFacts(age_male=40)),
    ("serious_disease", IntakeFacts(serious_disease=True), IntakeFacts(serious_disease=None)),
    (
        "recurrent_miscarriage",
        IntakeFacts(previous_pregnancies=["miscarriage", "miscarriage"]),
        IntakeFacts(previous_pregnancies=["miscarriage"]),
    ),
    (
        "recurrent_miscarriage",
        IntakeFacts(previous_pregnancies=["missed"]),
        IntakeFacts(previous_pregnancies=["birth"]),
    ),
]


@pytest.mark.parametrize(
    ("stop_id", "positive", "negative"), CASES, ids=[f"{c[0]}-{i}" for i, c in enumerate(CASES)]
)
def test_hard_stop_condition(table, stop_id, positive, negative):
    assert hard_stop_matches(table, stop_id, positive)
    assert not hard_stop_matches(table, stop_id, negative)


def test_all_hard_stops_from_claude_md_exist(table):
    ids = {s.id for s in table.hard_stops}
    assert ids == {
        "azoospermia",
        "tubal_blockage",
        "low_amh",
        "severe_endometriosis",
        "acute_pain",
        "pregnant",
        "under_18",
        "serious_disease",
        "recurrent_miscarriage",
    }


def test_proposed_recurrent_miscarriage_is_disabled_until_client_confirms(table):
    stop = next(s for s in table.hard_stops if s.id == "recurrent_miscarriage")
    assert stop.enabled is False
    assert (
        triggered(table, IntakeFacts(previous_pregnancies=["miscarriage", "miscarriage"])) is None
    )


def test_triggered_returns_first_in_table_order(table):
    f = IntakeFacts(sperm_quality="azoospermia", pregnant=True)
    assert triggered(table, f).id == "azoospermia"
    assert triggered(table, IntakeFacts()) is None
    assert triggered(table, IntakeFacts(planning="both", months_trying=8)) is None
