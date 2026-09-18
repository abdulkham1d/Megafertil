"""The intake schema — the only thing the routing rules look at (CLAUDE.md 6.1, 7).

`None` means "not known yet". Lists use `[]` for an explicit "none" (asked and denied)
and `None` for "not asked". The LLM extractor and the deterministic extractor both
emit this model; `merge` folds a new observation into the running facts.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Planning = Literal["female", "male", "both"]
Diagnosis = Literal[
    "azoospermia",
    "varicocele_grade_1",
    "varicocele_grade_2_3",
    "tubal_blockage",
    "adhesions",
    "endometriosis_mild",
    "endometriosis_severe",
    "low_amh",
    "pcos",
    "other_female",
    "other_male",
]
PregnancyOutcome = Literal["birth", "miscarriage", "missed", "abortion"]
TestName = Literal["spermogram", "ultrasound", "hormones", "genetics"]
SpermQuality = Literal["normal", "reduced", "azoospermia"]

FEMALE_DIAGNOSES: frozenset[str] = frozenset(
    {
        "tubal_blockage",
        "adhesions",
        "endometriosis_mild",
        "endometriosis_severe",
        "low_amh",
        "pcos",
        "other_female",
    }
)


class IntakeFacts(BaseModel):
    """Everything the agent may learn about the caller's situation. Facts only, no
    symptoms (CLAUDE.md 6.1)."""

    model_config = ConfigDict(extra="forbid")

    planning: Planning | None = None
    age_female: int | None = Field(default=None, ge=10, le=80)
    age_male: int | None = Field(default=None, ge=10, le=90)
    months_trying: int | None = Field(default=None, ge=0, le=600)
    previous_pregnancies: list[PregnancyOutcome] | None = None
    diagnoses: list[Diagnosis] | None = None
    amh: float | None = Field(default=None, ge=0, le=50)
    sperm_quality: SpermQuality | None = None
    tests_done: list[TestName] | None = None
    under_care: bool | None = None
    ivf_planned: bool | None = None
    acute_pain: bool | None = None
    pregnant: bool | None = None
    serious_disease: bool | None = None

    def known(self, key: str) -> bool:
        return getattr(self, key) is not None

    @property
    def has_female_diagnosis(self) -> bool:
        return bool(self.diagnoses) and any(d in FEMALE_DIAGNOSES for d in self.diagnoses)

    @property
    def min_age(self) -> int | None:
        ages = [a for a in (self.age_female, self.age_male) if a is not None]
        return min(ages) if ages else None


LIST_FIELDS = ("previous_pregnancies", "diagnoses", "tests_done")


def merge(current: IntakeFacts, update: IntakeFacts) -> IntakeFacts:
    """New scalar facts override; list facts accumulate (an explicit [] only fills an
    unknown slot, it never erases something the caller said earlier)."""
    data = current.model_dump()
    for key, value in update.model_dump().items():
        if value is None:
            continue
        if key in LIST_FIELDS:
            existing = data.get(key)
            if existing is None:
                data[key] = list(value)
            elif value:
                data[key] = list(dict.fromkeys([*existing, *value]))
        else:
            data[key] = value
    return IntakeFacts.model_validate(data)


MAX_DIAGNOSES_PER_TURN = 2


def reconcile(llm: IntakeFacts, rules: IntakeFacts, pending: str | None) -> IntakeFacts:
    """Fold the LLM's extraction and the deterministic extraction of one utterance.

    Small models invent facts: "nothing to report" values (`[]`, `False`, `True`) for
    slots the caller never mentioned, a `planning` value on an utterance about
    pregnancies, or every diagnosis in the enum when told "no diagnosis". Any of these
    would silently steer routing, so the policy is model-agnostic and strict:

    - whatever the deterministic extractor recognised wins outright (it is high
      precision by construction), lists included — no union with the LLM's list;
    - with a pending question, the LLM may only fill that slot; facts volunteered
      outside it are captured by the deterministic extractor and the hard-stop scan;
    - on the free-form opening utterance (no pending question) the LLM may add positive
      content, but not "none"/booleans, and not an implausible pile of diagnoses.
    """
    llm_data = llm.model_dump()
    rule_data = rules.model_dump()
    out: dict = {}
    for key, value in llm_data.items():
        if value is None:
            continue
        if rule_data[key] is not None:
            continue  # rules own this slot
        if key == pending:
            out[key] = value
        elif pending is None and value not in ([], False, True):
            out[key] = value
    diagnoses = out.get("diagnoses")
    if diagnoses and len(diagnoses) > MAX_DIAGNOSES_PER_TURN:
        out.pop("diagnoses")
    for key, value in rule_data.items():
        if value is not None:
            out[key] = value
    return IntakeFacts.model_validate(out)
