"""Number-word parsing, deterministic extraction, and the fake backend's intent rules."""

from __future__ import annotations

import pytest

from agent.intake.numbers import parse_numbers, parse_single
from agent.intake.rule_extract import answered_unknown, hard_stop_scan, rule_extract
from agent.lang import available, get_pack
from agent.llm.fake import classify_intent


def known(text, pending=None):
    return {
        k: v for k, v in rule_extract(text, "ru", pending).model_dump().items() if v is not None
    }


# ------------------------------------------------------------------ numbers
@pytest.mark.parametrize(
    ("text", "values"),
    [
        ("тридцать шесть лет", [(36, "years")]),
        ("полтора года", [(1.5, "years")]),
        ("8 месяцев", [(8, "months")]),
        ("два года и три месяца", [(2, "years"), (3, "months")]),
        ("сто двадцать пять", [(125, None)]),
        ("полгода", [(0.5, "years")]),
        ("36", [(36, None)]),
        ("0,15", [(0.15, None)]),
        ("две недели", [(2, "weeks")]),
    ],
)
def test_parse_numbers(text, values):
    got = [(m.value, m.unit) for m in parse_numbers(text, "ru")]
    assert got == values


def test_months_conversion():
    m = parse_numbers("полтора года", "ru")[0]
    assert m.months == 18
    assert parse_numbers("две недели", "ru")[0].months == 0
    assert parse_single("восемь", "ru") == 8
    assert parse_single("ничего", "ru") is None


def test_language_registry():
    assert available() == ("ru",)
    with pytest.raises(KeyError):
        get_pack("uz")
    with pytest.raises(KeyError):
        get_pack("de")


# ------------------------------------------------------------------ extraction
def test_extract_planning_and_duration():
    assert known("Мы с мужем планируем ребёнка уже полтора года") == {
        "planning": "both",
        "months_trying": 18,
    }
    assert known("Я одна планирую, полгода") == {"planning": "female", "months_trying": 6}
    assert known("Планируем больше года") == {"months_trying": 13}
    assert known("Восемь месяцев", pending="months_trying") == {"months_trying": 8}
    assert known("8", pending="months_trying") == {"months_trying": 8}
    assert known("три года назад была замершая", pending="months_trying")[
        "previous_pregnancies"
    ] == ["missed"]
    assert "months_trying" not in known(
        "Была одна замершая три года назад", pending="months_trying"
    )


def test_extract_ages():
    assert known("Мне 36, мужу 40") == {"planning": "both", "age_female": 36, "age_male": 40}
    assert known("мне 34, жене 30") == {"planning": "both", "age_female": 30, "age_male": 34}
    assert known("Мне тридцать шесть лет") == {"age_female": 36}
    assert known("Мне 42, у меня плохая спермограмма")["age_male"] == 42
    assert known("Мне 17 лет") == {"age_female": 17}
    assert "age_female" not in known("Мне уже полтора года не удаётся")


def test_extract_diagnoses_and_sperm():
    assert known("варикоцеле второй степени")["diagnoses"] == ["varicocele_grade_2_3"]
    assert known("небольшое варикоцеле")["diagnoses"] == ["varicocele_grade_1"]
    assert known("непроходимость труб")["diagnoses"] == ["tubal_blockage"]
    assert known("тяжёлый эндометриоз")["diagnoses"] == ["endometriosis_severe"]
    assert known("эндометриоз")["diagnoses"] == ["endometriosis_mild"]
    assert known("у меня СПКЯ")["diagnoses"] == ["pcos"]
    assert known("Диагнозов не ставили")["diagnoses"] == []
    azoo = known("у мужа азооспермия")
    assert azoo["sperm_quality"] == "azoospermia" and azoo["tests_done"] == ["spermogram"]
    assert known("спермограмма плохая")["sperm_quality"] == "reduced"
    assert known("спермограмма в норме")["sperm_quality"] == "normal"


def test_extract_amh_and_flags():
    f = known("АМГ 0,15, врач говорит низкий резерв")
    assert f["amh"] == 0.15 and "low_amh" in f["diagnoses"] and "hormones" in f["tests_done"]
    assert known("АМГ 2,1")["amh"] == 2.1 and "diagnoses" not in known("АМГ 2,1")
    assert known("у мужа острая боль")["acute_pain"] is True
    assert known("я беременна, две полоски")["pregnant"] is True
    assert known("у меня диабет")["serious_disease"] is True
    assert known("онкология в анамнезе")["serious_disease"] is True


def test_extract_lists_and_negations():
    assert known("Было два выкидыша и одна замершая")["previous_pregnancies"] == [
        "miscarriage",
        "missed",
    ]
    assert known("Беременностей не было")["previous_pregnancies"] == []
    assert known("Нет", pending="previous_pregnancies")["previous_pregnancies"] == []
    assert known("Сдавали спермограмму и УЗИ")["tests_done"] == ["spermogram", "ultrasound"]
    assert known("Анализы не сдавали")["tests_done"] == []
    assert known("все анализы сдали")["tests_done"] == ["spermogram", "ultrasound", "hormones"]
    assert known("Нет", pending="tests_done")["tests_done"] == []


def test_extract_booleans_with_pending():
    assert known("Да", pending="under_care")["under_care"] is True
    assert known("Нет", pending="under_care")["under_care"] is False
    assert known("Нет, не наблюдаемся.")["under_care"] is False
    assert known("Нигде не лечимся", pending="under_care")["under_care"] is False
    assert known("Yo'q, нет.", pending="under_care")["under_care"] is False
    assert known("наблюдаюсь у гинеколога")["under_care"] is True
    assert known("Да, планируем ЭКО")["ivf_planned"] is True
    assert known("ЭКО не планируем")["ivf_planned"] is False
    assert known("Нет", pending="ivf_planned")["ivf_planned"] is False
    assert "ivf_planned" not in known("Нет", pending="under_care")


def test_answered_unknown():
    assert answered_unknown("не знаю", "ru") and answered_unknown("Затрудняюсь ответить", "ru")
    assert not answered_unknown("восемь месяцев", "ru")


def test_hard_stop_scan_keeps_only_hard_stop_facts():
    scan = hard_stop_scan("Мне 36, мужу 40, планируем год, у меня непроходимость труб", "ru")
    assert (
        scan.diagnoses == ["tubal_blockage"]
        and scan.age_female is None
        and scan.months_trying is None
    )
    assert hard_stop_scan("варикоцеле второй степени", "ru").diagnoses is None
    assert hard_stop_scan("у мужа азооспермия", "ru").sperm_quality == "azoospermia"


# ------------------------------------------------------------------ intent
@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("Хочу поговорить с живым человеком", "request_human"),
        ("Перезвоните мне, пожалуйста", "request_human"),
        ("Спасибо, до свидания", "goodbye"),
        ("Всё понятно, пока", "goodbye"),
        ("Какая сегодня погода?", "off_topic"),
        ("Ты робот?", "off_topic"),
        ("Спасибо!", "small_talk"),
        ("Как дела?", "small_talk"),
        ("Сколько капсул в упаковке?", "product_question"),
        ("Как принимать Мега Фертил?", "product_question"),
        ("Можно ли принимать вместе с метформином?", "product_question"),
        ("Мы с мужем планируем ребёнка уже год", "intake_answer"),
        ("Мне 36, мужу 40", "intake_answer"),
        ("Нет", "intake_answer"),
        ("Мне поставили непроходимость труб. Можно ли принимать Мега Фертил?", "product_question"),
        ("Salom, мы с мужем планируем bola уже восемь месяцев", "intake_answer"),
    ],
)
def test_classify_intent(text, intent):
    assert classify_intent(text, "ru") == intent
