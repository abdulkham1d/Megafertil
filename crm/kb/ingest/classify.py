"""Risk tiers and review flags — CLAUDE.md section 9.

    1  factual (dosage, ingredients, storage, ordering, delivery)
    2  situational / emotional (long history, age, "is there hope")
    3  clinical claims (guarantees, percentages, protection from defects)

Tier 3 is detected first (a dosage answer that promises a percentage is still a claim),
then tier 1 by section or vocabulary, everything else is tier 2. The needs_review list
is fixed by the owner; the client approves each entry in admin before it can be spoken.
"""

from __future__ import annotations

import re

from kb.ingest.parse import ParsedEntry

NEEDS_REVIEW_NUMBERS: frozenset[int] = frozenset({65, 112, 193, 233, 348, 381, 399})

# Why each entry is flagged (CLAUDE.md §9), shown to the reviewer in the CRM UI. Russian
# because the client reads it next to the Russian entry text.
_PERCENT = "Конкретный процент успеха без ссылки на источник. Клиент подтверждает цифру и источник или убирает её."
_GUARANTEE = "Формулировка-гарантия. Противоречит Q9: ни один честный специалист не даёт стопроцентной гарантии."
REVIEW_NOTES: dict[int, str] = {
    65: _GUARANTEE + " («гарантирует правильное деление ДНК…»)",
    112: "Обещание результата («ваша пара обязательно будет следующей»). Противоречит Q9.",
    193: _PERCENT + " (86,7 %)",
    233: _GUARANTEE + " («на 100 % страхует»). Кроме того, волчья пасть и заячья губа не являются "
    "дефектами нервной трубки — фактическая ошибка.",
    348: _PERCENT + " («до 80 %+»)",
    381: _PERCENT + " («более чем у 80 % пар»)",
    399: _PERCENT
    + " («в 80 % таких случаев»); «наш комплекс решает именно эту задачу» звучит как гарантия.",
}
assert set(REVIEW_NOTES) == NEEDS_REVIEW_NUMBERS

FACTUAL_SECTIONS = (
    "Приём, дозировки, безопасность и совместимость",
    "Покупка, сертификация, логистика и общие вопросы",
)
FACTUAL_RE = re.compile(
    r"капсул|саше|\bмг\b|мкг|дозировк|дозы?\b|хранить|хранен|доставк|заказ|цен[аы]\b|стоимост"
    r"|состав|блистер|упаковк|принимать|приём|прием\b|запивать|срок годности|сертифик|производ",
    re.IGNORECASE,
)
CLAIM_RE = re.compile(
    r"\d+\s*%|\b100\b|гарант|страхует|предотврат|исключа[ею]т риск|доказан|обязательно (?:наступ|получ)"
    r"|вы (?:забеременеете|точно)|защищает (?:плод|от пороков|от дефектов)",
    re.IGNORECASE,
)


def risk_tier(entry: ParsedEntry) -> int:
    if CLAIM_RE.search(entry.answer):
        return 3
    if entry.section in FACTUAL_SECTIONS or FACTUAL_RE.search(entry.question):
        return 1
    return 2


def needs_review(entry: ParsedEntry) -> bool:
    return entry.number in NEEDS_REVIEW_NUMBERS


def review_note(entry: ParsedEntry) -> str:
    return REVIEW_NOTES.get(entry.number, "")
