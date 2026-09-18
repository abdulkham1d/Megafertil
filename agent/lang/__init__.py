"""Per-language resources (number words, lexicons) behind one registry.

Adding Uzbek = adding `agent/lang/uz.py` with the same `LanguagePack` fields and
registering it here; nothing else in the agent changes (CLAUDE.md rule 11).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from re import Pattern


@dataclass(frozen=True)
class NumberWords:
    units: dict[str, int]  # "ноль".."девятнадцать"
    tens: dict[str, int]  # "двадцать".."девяносто"
    hundreds: dict[str, int]
    half_words: dict[str, float]  # "полтора" -> 1.5, "полгода" -> 0.5 (years)
    year_units: tuple[str, ...]
    month_units: tuple[str, ...]
    week_units: tuple[str, ...]


@dataclass(frozen=True)
class Lexicon:
    """Keyword patterns (compiled regexes) used by the fake backend and by the
    deterministic extraction safety net."""

    goodbye: Pattern[str]
    request_human: Pattern[str]
    off_topic: Pattern[str]
    small_talk: Pattern[str]
    question_marker: Pattern[str]
    product_terms: Pattern[str]
    yes: Pattern[str]
    no: Pattern[str]
    unknown: Pattern[str]
    planning_both: Pattern[str]
    planning_female: Pattern[str]
    planning_male: Pattern[str]
    caller_is_male: Pattern[str]
    partner_male_age: Pattern[str]
    partner_female_age: Pattern[str]
    caller_age: Pattern[str]
    trying_context: Pattern[str]
    bare_duration: Pattern[str]
    diagnoses: dict[str, Pattern[str]]
    diagnosis_negated: Pattern[str]
    pregnancies: dict[str, Pattern[str]]
    no_pregnancies: Pattern[str]
    tests: dict[str, Pattern[str]]
    all_tests: Pattern[str]
    no_tests: Pattern[str]
    sperm_reduced: Pattern[str]
    sperm_normal: Pattern[str]
    amh_value: Pattern[str]
    under_care: Pattern[str]
    under_care_negated: Pattern[str]
    ivf_planned: Pattern[str]
    ivf_negated: Pattern[str]
    acute_pain: Pattern[str]
    pregnant: Pattern[str]
    serious_disease: Pattern[str]
    clarify_pick_first: Pattern[str]
    clarify_pick_second: Pattern[str]
    phone_number: Pattern[str]


@dataclass(frozen=True)
class LanguagePack:
    code: str
    numbers: NumberWords
    lexicon: Lexicon
    stopwords: frozenset[str] = field(default_factory=frozenset)


_PACKS: dict[str, LanguagePack] = {}


def register(pack: LanguagePack) -> None:
    _PACKS[pack.code] = pack


def get_pack(lang: str) -> LanguagePack:
    if lang not in _PACKS:
        if lang == "ru":
            from agent.lang import ru  # noqa: F401  (registers itself on import)
        elif lang == "uz":
            raise KeyError("Uzbek language pack is not implemented yet (agent/lang/uz.py)")
        else:
            raise KeyError(f"unknown language {lang!r}")
    return _PACKS[lang]


def available() -> tuple[str, ...]:
    get_pack("ru")
    return tuple(sorted(_PACKS))
