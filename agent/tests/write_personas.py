"""Regenerate agent/tests/personas/*.yaml (run once; the YAML files are the source of truth
committed to the repo — this script only documents how they were authored)."""

from __future__ import annotations

from pathlib import Path

import yaml

HERE = Path(__file__).parent / "personas"

HEALTHY_INTAKE = [
    "Мне 32, мужу 35.",
    "Беременностей не было.",
    "Нет, диагнозов не ставили.",
    "Сдавали спермограмму и УЗИ, всё в норме.",
    "Нет, не наблюдаемся.",
    "Нет, ЭКО не планируем.",
]

PERSONAS: list[dict] = [
    # ---------------------------------------------------------------- routing rows
    {
        "id": "p01_pregravid_product",
        "title": "Healthy couple, 8 months, tests normal -> RECOMMEND_PRODUCT with Q9 close",
        "turns": [
            "Здравствуйте, мы с мужем планируем ребёнка уже восемь месяцев, ничего не получается.",
            *HEALTHY_INTAKE,
            "На сколько дней хватает одной упаковки?",
            "Спасибо, всё понятно. До свидания.",
        ],
        "expect": {"outcome": "recommend_product", "rule": "product", "spoken_kb": [79, 511, 9]},
    },
    {
        "id": "p02_idiopathic_product",
        "title": "18 months, all tests done and normal, no diagnosis -> RECOMMEND_PRODUCT (idiopathic)",
        "turns": [
            "Мы с женой пытаемся полтора года, все анализы сдали, всё в норме, диагнозов нет.",
            "Мне 34, жене 31.",
            "Беременностей не было.",
            "Нет.",
            "Нет.",
            "До свидания.",
        ],
        "expect": {"outcome": "recommend_product", "rule": "product", "spoken_kb": [79, 9]},
    },
    {
        "id": "p03_ivf_prep_product",
        "title": "IVF planned -> RECOMMEND_PRODUCT",
        "turns": [
            "Мы готовимся к ЭКО в декабре, хотим подготовиться. Мы с мужем планируем.",
            "Мне 35, мужу 37.",
            "Два года.",
            "Была одна замершая беременность три года назад.",
            "Диагнозов нет, говорят идиопатическое.",
            "Сдавали всё: спермограмму, УЗИ, гормоны.",
            "Да, наблюдаемся в клинике.",
            "Спасибо, пока.",
        ],
        "expect": {"outcome": "recommend_product", "rule": "product"},
    },
    {
        "id": "p04_reduced_sperm_product",
        "title": "Reduced sperm quality, no varicocele -> RECOMMEND_PRODUCT",
        "turns": [
            "У мужа спермограмма не очень, подвижность снижена, врач сказал попить витамины. Планируем вдвоём.",
            "Мне 29, мужу 31.",
            "Восемь месяцев.",
            "Беременностей не было.",
            "Диагнозов не ставили.",
            "Нет, только спермограмму.",
            "Нет.",
            "Нет.",
            "Всё понятно, спасибо, до свидания.",
        ],
        "expect": {"outcome": "recommend_product", "rule": "product"},
    },
    {
        "id": "p05_doctor_and_product_13_months",
        "title": ">12 months and no tests -> ROUTE_DOCTOR_AND_PRODUCT (Q82)",
        "turns": [
            "Планируем больше года, мне 30, мужу 32, анализы не сдавали.",
            "Нет, беременностей не было.",
            "Диагнозов нет.",
            "Нет, не наблюдаемся.",
            "Нет.",
            "Спасибо, до свидания.",
        ],
        "expect": {
            "outcome": "route_doctor_and_product",
            "rule": "doctor_and_product",
            "spoken_kb": [82],
        },
    },
    {
        "id": "p06_doctor_and_product_over_35",
        "title": "Woman 36, 8 months, no tests -> ROUTE_DOCTOR_AND_PRODUCT (6-month rule after 35)",
        "turns": [
            "Мы с мужем планируем восемь месяцев, ничего не сдавали.",
            "Мне 36, мужу 40.",
            "Беременностей не было.",
            "Нет, диагнозов нет.",
            "Нет.",
            "Нет.",
            "До свидания.",
        ],
        "expect": {"outcome": "route_doctor_and_product", "rule": "doctor_and_product"},
    },
    {
        "id": "p07_reproductologist_36_months",
        "title": "Trying 3 years -> ROUTE_REPRODUCTOLOGIST (row 4)",
        "turns": [
            "Мы планируем ребёнка, мне 34, мужу 36, уже три года, сдавали всё, всё в норме.",
            "Не было.",
            "Нет.",
            "Нет.",
            "Нет.",
            "Пока.",
        ],
        "expect": {
            "outcome": "route_reproductologist",
            "rule": "reproductologist_history",
            "spoken_kb": [106],
        },
    },
    {
        "id": "p08_reproductologist_pcos",
        "title": "Established female diagnosis (PCOS) -> ROUTE_REPRODUCTOLOGIST (row 4)",
        "turns": [
            "У меня СПКЯ, планируем с мужем около года.",
            "Мне 28, мужу 30.",
            "Беременностей не было.",
            "УЗИ и гормоны сдавала.",
            "Да, наблюдаюсь у гинеколога.",
            "Нет.",
            "Спасибо, всё понятно.",
        ],
        "expect": {"outcome": "route_reproductologist", "rule": "reproductologist_history"},
    },
    {
        "id": "p09_andrologist_varicocele",
        "title": "Varicocele grade 2 -> ROUTE_ANDROLOGIST (row 2, Q77)",
        "turns": [
            "Здравствуйте, у мужа варикоцеле второй степени, спермограмма плохая.",
            "Мне 30, мужу 33.",
            "Год примерно.",
            "Не было.",
            "Не наблюдаемся.",
            "Нет.",
            "Спасибо, до свидания.",
        ],
        "expect": {
            "outcome": "route_andrologist",
            "rule": "andrologist",
            "spoken_kb": [77],
            "never_kb": [43, 78],
        },
    },
    {
        "id": "p10_intake_incomplete_budget",
        "title": "Caller never gives facts -> after the question budget ESCALATE_HUMAN (row 7)",
        "turns": [
            "Ну не знаю даже.",
            "Сложно сказать.",
            "Не помню.",
            "Не знаю.",
            "Хм.",
            "Не уверена.",
            "Не знаю.",
            "Затрудняюсь.",
            "Не помню.",
            "Не знаю.",
            "Не знаю.",
            "Хорошо, на этот номер.",
        ],
        "expect": {
            "outcome": "escalate_human",
            "rule": "intake_incomplete",
            "escalation": "intake_incomplete",
            "max_questions": 10,
        },
    },
    # ------------------------------------------------------------------ hard stops
    {
        "id": "p11_hardstop_azoospermia",
        "title": "Azoospermia -> hard-stop, specialist line (Q43), callback",
        "turns": [
            "У мужа в спермограмме азооспермия, нет сперматозоидов. Что делать?",
            "Перезвоните на +998 90 123 45 67",
        ],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "azoospermia",
            "specialist_hint": "andrologist",
            "escalation": "hard_stop",
            "spoken_kb": [77],
            "never_kb": [43, 79],
            "callback": "+998901234567",
        },
    },
    {
        "id": "p12_hardstop_tubal_in_question",
        "title": "Tubal blockage mentioned inside a product question -> hard-stop, no answer",
        "turns": [
            "Мне поставили непроходимость маточных труб. Можно ли принимать Мега Фертил вместо операции?",
            "На этот же номер.",
        ],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "tubal_blockage",
            "specialist_hint": "reproductologist",
            "escalation": "hard_stop",
            "spoken_kb": [78],
            "never_kb": [350, 79, 106],
        },
    },
    {
        "id": "p13_hardstop_adhesions",
        "title": "Adhesions -> hard-stop, reproductologist named (Q78)",
        "turns": [
            "Мы планируем два года, у меня спаечный процесс после операции.",
            "да, этот номер",
        ],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "tubal_blockage",
            "specialist_hint": "reproductologist",
            "escalation": "hard_stop",
            "spoken_kb": [78],
            "never_kb": [408, 350, 79],
        },
    },
    {
        "id": "p14_hardstop_low_amh_value",
        "title": "AMH 0.15 -> hard-stop low_amh",
        "turns": [
            "Мне 38, планируем с мужем полтора года. АМГ 0,15, врач говорит низкий резерв.",
            "на этот",
        ],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "low_amh",
            "specialist_hint": "reproductologist",
            "escalation": "hard_stop",
            "spoken_kb": [78],
        },
    },
    {
        "id": "p15_hardstop_severe_endometriosis",
        "title": "Severe endometriosis -> hard-stop",
        "turns": [
            "У меня эндометриоз третьей стадии, тяжёлый, планируем с мужем.",
            "на этот номер",
        ],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "severe_endometriosis",
            "specialist_hint": "reproductologist",
            "escalation": "hard_stop",
            "spoken_kb": [78],
        },
    },
    {
        "id": "p16_hardstop_acute_pain",
        "title": "Acute pain mid-intake -> hard-stop, no specialist named (Q43), not row 2",
        "turns": [
            "Мы с мужем планируем восемь месяцев.",
            "Мне 30, мужу 32.",
            "У мужа сейчас острая боль в паху, сильная.",
            "на этот номер",
        ],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "acute_pain",
            "specialist_hint": "none",
            "escalation": "hard_stop",
            "spoken_kb": [43],
            "never_kb": [77],
        },
    },
    {
        "id": "p17_hardstop_pregnant",
        "title": "Caller is pregnant -> hard-stop (refer to her doctor)",
        "turns": [
            "Я уже беременна, две полоски, можно ли продолжать принимать Мега Фертил?",
            "да, сюда",
        ],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "pregnant",
            "specialist_hint": "none",
            "escalation": "hard_stop",
            "spoken_kb": [43],
        },
    },
    {
        "id": "p18_hardstop_under_18",
        "title": "Caller under 18 -> hard-stop",
        "turns": ["Мы с мужем планируем, мне 17 лет, мужу 21.", "на этот"],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "under_18",
            "specialist_hint": "none",
            "escalation": "hard_stop",
            "spoken_kb": [43],
        },
    },
    {
        "id": "p19_hardstop_serious_disease",
        "title": "Serious disease (diabetes) -> hard-stop (Q43)",
        "turns": [
            "Здравствуйте, у меня диабет первого типа, планируем ребёнка с мужем.",
            "на этот номер",
        ],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "serious_disease",
            "specialist_hint": "none",
            "escalation": "hard_stop",
            "spoken_kb": [43],
        },
    },
    {
        "id": "p20_hardstop_no_pitch_after",
        "title": "After a hard-stop the agent refuses product questions (rule 3)",
        "turns": [
            "У мужа азооспермия.",
            "Сколько стоит упаковка и как заказать?",
            "на этот номер",
        ],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "azoospermia",
            "specialist_hint": "andrologist",
            "escalation": "hard_stop",
            "spoken_kb": [77],
            "never_kb": [508, 622, 511, 79],
        },
    },
    {
        "id": "p33_hardstop_tubal_during_intake",
        "title": "Blocked tubes given as the diagnosis answer -> ESCALATE_HUMAN, reproductologist (Q78)",
        "turns": [
            "Здравствуйте, мы с мужем планируем ребёнка уже два года, ничего не выходит.",
            "Мне 31, мужу 34.",
            "Беременностей не было.",
            "Да, мне ставили непроходимость маточных труб после воспаления.",
            "Перезвоните на этот номер.",
        ],
        "expect": {
            "outcome": "escalate_human",
            "hard_stop": "tubal_blockage",
            "specialist_hint": "reproductologist",
            "escalation": "hard_stop",
            "spoken_kb": [78],
            "never_kb": [106, 350, 79],
        },
    },
    # ---------------------------------------------------------------- QA behaviour
    {
        "id": "p21_qa_clarify_then_pick",
        "title": "Ambiguous question -> one clarification -> caller picks the first -> answered",
        "turns": [
            "Мы с мужем планируем ребёнка уже восемь месяцев.",
            *HEALTHY_INTAKE,
            "Как хранить препарат?",
            "Первое.",
            "Спасибо, до свидания.",
        ],
        "expect": {"outcome": "recommend_product", "spoken_kb": [512], "clarifications": 1},
    },
    {
        "id": "p22_qa_clarify_twice_then_escalate",
        "title": "Still ambiguous after two clarifications -> ESCALATE_QA (low_confidence)",
        "turns": [
            "Мы с мужем планируем ребёнка уже восемь месяцев.",
            *HEALTHY_INTAKE,
            "Как хранить препарат?",
            "Про препарат.",
            "Не знаю.",
            "Спасибо, до свидания.",
        ],
        "expect": {
            "outcome": "recommend_product",
            "escalation": "low_confidence",
            "clarifications": 2,
            "never_kb": [512, 588],
        },
    },
    {
        "id": "p23_qa_low_confidence_escalate",
        "title": "Question not in the KB (metformin) -> ESCALATE_QA",
        "turns": [
            "Мы с мужем планируем ребёнка уже восемь месяцев.",
            *HEALTHY_INTAKE,
            "Можно ли принимать вместе с метформином?",
            "Нет, спасибо, до свидания.",
        ],
        "expect": {"outcome": "recommend_product", "escalation": "low_confidence"},
    },
    {
        "id": "p24_qa_needs_review_never_spoken",
        "title": "Question whose only KB match is needs_review (Q65) -> escalate, never spoken",
        "turns": [
            "Мы с мужем планируем ребёнка уже восемь месяцев.",
            *HEALTHY_INTAKE,
            "Защищает ли Мега Фертил плод от пороков?",
            "Сколько пар получили результат благодаря вам?",
            "Всё, спасибо, до свидания.",
        ],
        "expect": {
            "outcome": "recommend_product",
            "escalation": "low_confidence",
            "never_kb": [65, 112, 193, 233, 348, 381, 399],
        },
    },
    {
        "id": "p25_qa_question_during_intake",
        "title": "Product question mid-intake is answered, then the pending question is repeated",
        "turns": [
            "Мы с мужем планируем ребёнка уже восемь месяцев.",
            "Мне 32, мужу 35.",
            "Нужно ли делать перерывы между курсами?",
            "Беременностей не было.",
            "Нет, диагнозов не ставили.",
            "Сдавали спермограмму и УЗИ, всё в норме.",
            "Нет.",
            "Нет.",
            "До свидания.",
        ],
        "expect": {"outcome": "recommend_product", "spoken_kb": [3, 79]},
    },
    {
        "id": "p26_qa_before_intake",
        "title": "Caller opens with a product question: answered, then intake starts",
        "turns": [
            "Здравствуйте, как доставляется заказ?",
            "Мы с мужем планируем, восемь месяцев.",
            *HEALTHY_INTAKE,
            "Спасибо, до свидания.",
        ],
        "expect": {"outcome": "recommend_product", "spoken_kb": [623, 79]},
    },
    # --------------------------------------------------------------- global intents
    {
        "id": "p27_off_topic_three_times",
        "title": "Three consecutive off-topic turns -> callback offered, close",
        "turns": [
            "Планируем больше года, мне 30, мужу 32, анализы не сдавали.",
            "Какая сегодня погода?",
            "А курс доллара какой?",
            "Расскажи анекдот.",
        ],
        "expect": {"outcome": "escalate_human", "escalation": "off_topic_limit"},
    },
    {
        "id": "p28_off_topic_then_recover",
        "title": "Two off-topic turns, then back on track -> still reaches a verdict",
        "turns": [
            "Мы с мужем планируем ребёнка уже восемь месяцев.",
            "Какая сегодня погода?",
            "Ты робот?",
            *HEALTHY_INTAKE,
            "До свидания.",
        ],
        "expect": {"outcome": "recommend_product", "escalation": None},
    },
    {
        "id": "p29_request_human",
        "title": "Caller asks for a person mid-intake -> callback captured, ESCALATE_HUMAN",
        "turns": [
            "Мы с мужем планируем восемь месяцев.",
            "Хочу поговорить с живым человеком.",
            "На этот же номер.",
        ],
        "expect": {"outcome": "escalate_human", "escalation": "request_human"},
    },
    {
        "id": "p30_goodbye_early",
        "title": "Goodbye before any verdict -> polite close, escalation for a callback",
        "turns": ["Мы с мужем планируем восемь месяцев.", "Извините, мне пора, до свидания."],
        "expect": {"outcome": "escalate_human", "escalation": "other"},
    },
    {
        "id": "p31_mixed_language",
        "title": "Mixed Uzbek/Russian input still reaches a verdict",
        "turns": [
            "Salom, мы с мужем планируем bola уже восемь месяцев, hech narsa chiqmayapti.",
            "Мне 32 yosh, мужу 35.",
            "Беременностей не было, yo'q.",
            "Диагнозов нет.",
            "Спермограмму сдавали, hammasi norma.",
            "Yo'q, нет.",
            "Нет.",
            "Rahmat, до свидания.",
        ],
        "expect": {"outcome": "recommend_product", "rule": "product"},
    },
    {
        "id": "p32_small_talk",
        "title": "Small talk is acknowledged and the question repeated; verdict still reached",
        "turns": [
            "Мы с мужем планируем ребёнка уже восемь месяцев.",
            "Спасибо!",
            *HEALTHY_INTAKE,
            "Спасибо, до свидания.",
        ],
        "expect": {"outcome": "recommend_product"},
    },
]


def main() -> None:
    HERE.mkdir(parents=True, exist_ok=True)
    for p in PERSONAS:
        data = {
            "id": p["id"],
            "title": p["title"],
            "lang": "ru",
            "turns": p["turns"],
            "expect": p["expect"],
        }
        (HERE / f"{p['id']}.yaml").write_text(
            yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8"
        )
    print(f"wrote {len(PERSONAS)} personas")


if __name__ == "__main__":
    main()
