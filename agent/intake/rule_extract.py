"""Deterministic intake extraction from one caller utterance.

Used (a) as the extraction "LLM" of the fake backend, so every test is reproducible,
and (b) in production as a safety net that fills numeric slots and yes/no answers to
the pending question when the LLM leaves them empty. It never decides routing.

All language knowledge comes from agent.lang; the code is language-neutral.
"""

from __future__ import annotations

from agent.intake.numbers import parse_numbers
from agent.intake.schema import IntakeFacts
from agent.lang import Lexicon, get_pack

_DIAGNOSIS_PRIORITY = (
    "azoospermia",
    "varicocele_grade_2_3",
    "varicocele_grade_1",
    "tubal_blockage",
    "adhesions",
    "endometriosis_severe",
    "endometriosis_mild",
    "low_amh",
    "pcos",
    "other_female",
    "other_male",
)
_SHADOWED = {
    "varicocele_grade_1": "varicocele_grade_2_3",
    "endometriosis_mild": "endometriosis_severe",
}


def _number_after(match_group: str, lang: str) -> int | None:
    """An age mentioned right after a pronoun; durations and implausible values are ignored."""
    found = parse_numbers(match_group, lang)
    if not found:
        return None
    mention = found[0]
    if mention.unit in ("months", "weeks") or not 10 <= mention.value <= 90:
        return None
    return int(mention.value)


def _ages(text: str, lx: Lexicon, lang: str, planning: str | None) -> tuple[int | None, int | None]:
    age_female = age_male = None
    caller_male = bool(lx.caller_is_male.search(text))
    if m := lx.partner_male_age.search(text):
        age_male = _number_after(m.group(1), lang)
        caller_male = False
    if m := lx.partner_female_age.search(text):
        age_female = _number_after(m.group(1), lang)
        caller_male = True
    if m := lx.caller_age.search(text):
        value = _number_after(m.group(1), lang)
        if value is not None:
            if caller_male or planning == "male":
                age_male = age_male or value
            else:
                age_female = age_female or value
    if age_female is None and age_male is None:
        # "36 лет" alone, without pronouns: attribute to the caller by planning
        for mention in parse_numbers(text, lang):
            if (
                mention.unit == "years"
                and 15 <= mention.value <= 80
                and not lx.trying_context.search(text[: mention.start])
            ):
                if caller_male or planning == "male":
                    age_male = int(mention.value)
                else:
                    age_female = int(mention.value)
                break
    return age_female, age_male


def _months_trying(text: str, lx: Lexicon, lang: str, pending: str | None) -> int | None:
    mentions = parse_numbers(text, lang)
    for mention in mentions:
        if mention.months is None:
            continue
        if text[mention.end : mention.end + 12].lstrip().startswith("назад"):
            continue  # "три года назад" is a point in time, not a planning period
        window = text[max(0, mention.start - 60) : mention.end + 40].lower()
        looks_like_age = mention.unit == "years" and 15 <= mention.value <= 80
        if pending == "months_trying" and not looks_like_age:
            return mention.months
        if lx.trying_context.search(window) and not looks_like_age:
            return mention.months
    if pending == "months_trying" and len(text.split()) <= 3:
        for mention in mentions:  # a bare "8" as the whole answer to the duration question
            if mention.unit is None and mention.value <= 120:
                return int(mention.value)
    if m := lx.bare_duration.search(text):
        if pending == "months_trying" or lx.trying_context.search(text):
            qualifier = (m.group(1) or "").lower()
            base = (
                12
                if m.group(2).lower().startswith("год") or m.group(2).lower().startswith("лет")
                else 1
            )
            if qualifier in ("пару", "два"):
                base *= 2
            elif qualifier in ("несколько", "много"):
                base *= 3
            return base + (1 if qualifier in ("больше", "более", "свыше") else 0)
    return None


def _diagnoses(text: str, lx: Lexicon) -> list[str] | None:
    found: list[str] = []
    for name in _DIAGNOSIS_PRIORITY:
        if lx.diagnoses[name].search(text):
            shadow = _SHADOWED.get(name)
            if shadow and shadow in found:
                continue
            found.append(name)
    if found:
        return found
    if lx.diagnosis_negated.search(text):
        return []
    return None


def _list_field(
    text: str, patterns: dict, negated, pending_key: str | None, key: str, lx: Lexicon
) -> list[str] | None:
    found = [name for name, rx in patterns.items() if rx.search(text)]
    if found:
        return found
    if negated.search(text) or (pending_key == key and lx.no.search(text.strip())):
        return []
    return None


def _bool_field(
    text: str, positive, negative, pending_key: str | None, key: str, lx: Lexicon
) -> bool | None:
    if negative is not None and negative.search(text):
        return False
    if positive.search(text):
        return True
    if pending_key == key:
        stripped = text.strip()
        if lx.yes.search(stripped):
            return True
        if lx.no.search(stripped):
            return False
    return None


def rule_extract(utterance: str, lang: str, pending: str | None = None) -> IntakeFacts:
    lx = get_pack(lang).lexicon
    text = utterance.strip()
    lowered = text.lower()

    planning = None
    if lx.planning_both.search(lowered):
        planning = "both"
    elif lx.planning_male.search(lowered):
        planning = "male"
    elif lx.planning_female.search(lowered):
        planning = "female"
    elif pending == "planning":
        if lx.yes.search(lowered):
            planning = "both"

    age_female, age_male = _ages(lowered, lx, lang, planning)
    diagnoses = _diagnoses(lowered, lx)

    sperm_quality = None
    if lx.diagnoses["azoospermia"].search(lowered):
        sperm_quality = "azoospermia"
    elif lx.sperm_reduced.search(lowered):
        sperm_quality = "reduced"
    elif lx.sperm_normal.search(lowered):
        sperm_quality = "normal"

    amh = None
    if m := lx.amh_value.search(lowered):
        amh = float(m.group(1).replace(",", "."))
        if amh < 0.2 and (diagnoses is None or "low_amh" not in diagnoses):
            diagnoses = [*(diagnoses or []), "low_amh"]

    tests = _list_field(lowered, lx.tests, lx.no_tests, pending, "tests_done", lx)
    if lx.all_tests.search(lowered):
        tests = list(dict.fromkeys([*(tests or []), "spermogram", "ultrasound", "hormones"]))
    if tests is not None and sperm_quality is not None and "spermogram" not in tests:
        tests = [*tests, "spermogram"]
    if tests is None and sperm_quality is not None:
        tests = ["spermogram"]

    facts = IntakeFacts(
        planning=planning,
        age_female=age_female,
        age_male=age_male,
        months_trying=_months_trying(lowered, lx, lang, pending),
        previous_pregnancies=_list_field(
            lowered, lx.pregnancies, lx.no_pregnancies, pending, "previous_pregnancies", lx
        ),
        diagnoses=diagnoses,
        amh=amh,
        sperm_quality=sperm_quality,
        tests_done=tests,
        under_care=_bool_field(
            lowered, lx.under_care, lx.under_care_negated, pending, "under_care", lx
        ),
        ivf_planned=_bool_field(
            lowered, lx.ivf_planned, lx.ivf_negated, pending, "ivf_planned", lx
        ),
        acute_pain=True if lx.acute_pain.search(lowered) else None,
        pregnant=True if lx.pregnant.search(lowered) else None,
        serious_disease=True if lx.serious_disease.search(lowered) else None,
    )
    return facts


def answered_unknown(utterance: str, lang: str) -> bool:
    return bool(get_pack(lang).lexicon.unknown.search(utterance.lower()))


HARD_STOP_DIAGNOSES = frozenset({"tubal_blockage", "adhesions", "endometriosis_severe", "low_amh"})


def hard_stop_scan(utterance: str, lang: str) -> IntakeFacts:
    """The subset of facts that can trigger a hard-stop, from any utterance (rule 3)."""
    facts = rule_extract(utterance, lang)
    diagnoses = [d for d in (facts.diagnoses or []) if d in HARD_STOP_DIAGNOSES] or None
    return IntakeFacts(
        diagnoses=diagnoses,
        sperm_quality="azoospermia" if facts.sperm_quality == "azoospermia" else None,
        amh=facts.amh,
        acute_pain=facts.acute_pain,
        pregnant=facts.pregnant,
        serious_disease=facts.serious_disease,
    )
