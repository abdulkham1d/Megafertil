"""Number-word parsing for intake utterances ("тридцать шесть лет", "полтора года", "8 месяцев").

Language resources come from agent.lang; Russian is implemented, Uzbek slots in by
adding a NumberWords table. Output is a list of mentions with an optional duration unit
so the extractor can tell an age ("36 лет") from a planning period ("2 года").
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from agent.lang import NumberWords, get_pack

_TOKEN_RE = re.compile(r"\d+(?:[.,]\d+)?|[^\W\d_]+(?:-[^\W\d_]+)?", re.UNICODE)


@dataclass(frozen=True)
class NumberMention:
    value: float
    unit: str | None  # "years" | "months" | "weeks" | None
    start: int
    end: int

    @property
    def months(self) -> int | None:
        if self.unit == "years":
            return round(self.value * 12)
        if self.unit == "months":
            return round(self.value)
        if self.unit == "weeks":
            return round(self.value / 4.33)
        return None


def _unit_of(word: str, nw: NumberWords) -> str | None:
    w = word.lower().rstrip(".,;:!?")
    if w in nw.year_units:
        return "years"
    if w in nw.month_units:
        return "months"
    if w in nw.week_units:
        return "weeks"
    return None


def _word_value(word: str, nw: NumberWords) -> float | None:
    w = word.lower()
    for table in (nw.units, nw.tens, nw.hundreds):
        if w in table:
            return float(table[w])
    if w in nw.half_words:
        return nw.half_words[w]
    return None


def parse_numbers(text: str, lang: str) -> list[NumberMention]:
    nw = get_pack(lang).numbers
    tokens = [(m.group(0), m.start(), m.end()) for m in _TOKEN_RE.finditer(text)]
    mentions: list[NumberMention] = []
    i = 0
    while i < len(tokens):
        word, start, end = tokens[i]
        value: float | None
        if word[0].isdigit():
            value = float(word.replace(",", "."))
            j = i + 1
        else:
            value = _word_value(word, nw)
            if value is None:
                i += 1
                continue
            j = i + 1
            # compound numerals: hundreds + tens + units, e.g. "тридцать шесть"
            if word.lower() in nw.hundreds or word.lower() in nw.tens:
                while j < len(tokens):
                    nxt = tokens[j][0].lower()
                    if nxt in nw.tens and word.lower() in nw.hundreds and value % 100 == 0:
                        value += nw.tens[nxt]
                    elif nxt in nw.units and nw.units[nxt] < 10 and value % 10 == 0:
                        value += nw.units[nxt]
                    else:
                        break
                    end = tokens[j][2]
                    j += 1
        unit = None
        if word.lower() in ("полгода", "пол"):
            unit = "years"
            if word.lower() == "пол" and j < len(tokens) and tokens[j][0].lower() == "года":
                end = tokens[j][2]
                j += 1
        elif j < len(tokens):
            unit = _unit_of(tokens[j][0], nw)
            if unit:
                end = tokens[j][2]
                j += 1
        mentions.append(NumberMention(value=value, unit=unit, start=start, end=end))
        i = j
    return mentions


def parse_single(text: str, lang: str) -> float | None:
    """First number in a short answer ("36", "тридцать шесть", "восемь месяцев")."""
    found = parse_numbers(text, lang)
    return found[0].value if found else None
