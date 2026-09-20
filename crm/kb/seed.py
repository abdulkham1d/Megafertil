"""A handful of real KB entries (verbatim from kb/source/Мега_фертил_624.pdf) so that
demo transcripts can reference KB entries before Phase 1 ingests all 624.

Phase 1 ingest upserts by `number`, so these rows are overwritten, not duplicated.
`section` is left empty where the PDF's section boundary was not verified. Q65 is on
the CLAUDE.md section 9 needs_review list and is seeded with that flag so the
"approve" admin action can be demonstrated on genuine data.
"""

from __future__ import annotations

from kb.ingest.classify import REVIEW_NOTES
from kb.models import KBEntry, RiskTier

ROUTING_SECTION = "Сервис, консультация и маршрутизация к врачу"

# number, section, question_ru, answer_ru, risk_tier, needs_review
SEED_ENTRIES: tuple[tuple[int, str, str, str, int, bool], ...] = (
    (
        3,
        ROUTING_SECTION,
        "Нужно ли делать перерывы между курсами?",
        "Комплекс можно принимать непрерывно до наступления беременности в течение "
        "3–6 месяцев без необходимость делать перерывы.",
        RiskTier.FACTUAL,
        False,
    ),
    (
        9,
        ROUTING_SECTION,
        "Гарантируете ли вы беременность?",
        "Ни один честный специалист не даёт 100% гарантии, но мы максимализируем "
        "ваши шансы на успех.",
        RiskTier.SITUATIONAL,
        False,
    ),
    (
        40,
        "",
        "Как понять, что мне пора к репродуктологу?",
        "Если регулярная незащищенная половая жизнь не приводит к беременности более "
        "12 месяцев (или 6 месяцев после 35 лет).",
        RiskTier.SITUATIONAL,
        False,
    ),
    (
        43,
        "",
        "Что если у меня сложное заболевание?",
        "Мы сразу перенаправим вас к профильному медицинскому специалисту высшей категории.",
        RiskTier.SITUATIONAL,
        False,
    ),
    (
        65,
        "",
        "Защищает ли Мега Фертил будущий плод от врожденных пороков?",
        "Да, благодаря Quatrefolic®, B12 и цинку препарат гарантирует правильное деление "
        "ДНК и формирование нервной трубки с первых дней.",
        RiskTier.CLINICAL,
        True,
    ),
    (
        72,
        "",
        "Насколько быстро компоненты всасываются в организм?",
        "Благодаря разделению на три капсулы и форме Quatrefolic®, усвоение начинается "
        "уже через 20–30 минут после приема.",
        RiskTier.FACTUAL,
        False,
    ),
    (
        77,
        "",
        "Когда консультант направит к урологу-андрологу?",
        "При азооспермии, варикоцеле 2–3 степени или острых болях.",
        RiskTier.SITUATIONAL,
        False,
    ),
    (
        79,
        "",
        "Когда решением становится Мега Фертил?",
        "При прегравидарной подготовке, идиопатическом бесплодии, снижении качества "
        "спермы и подготовке к ЭКО.",
        RiskTier.SITUATIONAL,
        False,
    ),
    (
        82,
        "",
        "Что делать, если рекомендован и Мега Фертил, и врач?",
        "Мега Фертил обеспечит нутритивную поддержку, пока вы проходите плановое обследование.",
        RiskTier.SITUATIONAL,
        False,
    ),
    (
        511,
        "",
        "На сколько дней хватает одной упаковки (180 капсул)?",
        "Один комплект из 180 капсул рассчитан ровно на 30 дней приема. На 3-месячный "
        "курс требуется 3 упаковки на человека.",
        RiskTier.FACTUAL,
        False,
    ),
    (
        512,
        "",
        "Как правильно хранить препарат?",
        "В сухом месте при температуре не выше 25°C, вне прямых солнечных лучей.",
        RiskTier.FACTUAL,
        False,
    ),
    (
        515,
        "",
        "Как правильно принимать Мега Фертил?",
        "По 1 капсуле (или пакету-саше, в зависимости от формы) 1–2 раза в день во время "
        "или сразу после еды, запивая водой.",
        RiskTier.FACTUAL,
        False,
    ),
    (
        623,
        "",
        "Как доставляется заказ?",
        "В плотной конфиденциальной упаковке без сторонних надписей в день оформления.",
        RiskTier.FACTUAL,
        False,
    ),
)


def seed_kb_entries() -> int:
    """Create missing seed entries; never overwrite existing rows. Returns count created."""
    created = 0
    for number, section, question, answer, tier, needs_review in SEED_ENTRIES:
        _, was_created = KBEntry.objects.get_or_create(
            number=number,
            defaults={
                "section": section,
                "question_ru": question,
                "answer_ru": answer,
                "risk_tier": tier,
                "needs_review": needs_review,
                "review_note": REVIEW_NOTES.get(number, "") if needs_review else "",
                "active": True,
            },
        )
        created += int(was_created)
    return created
