from __future__ import annotations

import io
import json

import pytest
from django.conf import settings
from django.core.management import call_command

from kb.ingest.classify import NEEDS_REVIEW_NUMBERS, needs_review, risk_tier
from kb.ingest.parse import ParsedEntry, Problem, parse_entry, parse_lines, parse_pdf
from kb.ingest.report import entries_json, render_report
from kb.models import KBEntry

PDF = settings.BASE_DIR.parent / "kb" / "source" / "Мега_фертил_624.pdf"

SAMPLE_LINES = [
    "Сервис, консультация и маршрутизация к врачу",
    "1. **Кто проводит консультации?** Сертифицированные специалисты по",
    "нутрициологии. _(в 4/4",
    "файлах)_",
    "2. **Сколько капсул в упаковке?** 180 капсул на 30 дней.",
    "## Приём, дозировки, безопасность и совместимость",
    "3. **Гарантируете ли вы результат?** Да, 100% гарантия успеха!",
    "4. **Без вопросительного знака** Ответ.",
    "---",
    "_Итого без дублей: 4 вопросов._",
]


# ------------------------------------------------------------------ parser
def test_parse_lines_joins_wrapped_lines_and_sections():
    kb = parse_lines(SAMPLE_LINES)
    assert [e.number for e in kb.entries] == [1, 2, 3, 4]
    e1 = kb.by_number[1]
    assert e1.question == "Кто проводит консультации?"
    assert e1.answer == "Сертифицированные специалисты по нутрициологии." and e1.source_count == 4
    assert kb.by_number[2].source_count is None
    assert [(s.title, s.first_number, s.last_number) for s in kb.sections] == [
        ("Сервис, консультация и маршрутизация к врачу", 1, 2),
        ("Приём, дозировки, безопасность и совместимость", 3, 4),
    ]
    assert [p.number for p in kb.problems] == [4]  # question without '?'


def test_parse_entry_problems():
    assert isinstance(parse_entry("5. no bold question", ""), Problem)
    assert isinstance(parse_entry("5. **Q?**", ""), Problem)
    assert isinstance(parse_entry("5. ** ** answer", ""), Problem)


def test_numbering_gaps_and_duplicates_are_reported():
    kb = parse_lines(["1. **A?** a.", "3. **C?** c.", "3. **D?** d."])
    messages = {(p.number, p.message.split(" ")[0]) for p in kb.problems}
    assert (3, "duplicate") in messages and (2, "entry") in messages


@pytest.mark.skipif(not PDF.exists(), reason="client PDF not present")
def test_parse_real_pdf():
    kb = parse_pdf(PDF)
    assert len(kb.entries) == 624 and not kb.problems
    assert len(kb.sections) == 9
    assert kb.by_number[624].number == 624
    assert all(e.question.endswith("?") for e in kb.entries)


# ------------------------------------------------------------------ classify
def entry(number: int, q: str, a: str, section: str = "") -> ParsedEntry:
    return ParsedEntry(number, section, q, a, None)


def test_risk_tiers():
    assert risk_tier(entry(1, "Как хранить препарат?", "В сухом месте.")) == 1
    assert (
        risk_tier(entry(2, "Что-то?", "Ответ.", "Покупка, сертификация, логистика и общие вопросы"))
        == 1
    )
    assert risk_tier(entry(3, "Есть ли надежда после 40?", "Мы поддержим вас.")) == 2
    assert risk_tier(entry(4, "Сколько капсул?", "Успех в 86.7% случаев!")) == 3
    assert (
        risk_tier(entry(5, "Защищает ли от пороков?", "Да, гарантирует формирование трубки.")) == 3
    )


def test_needs_review_list():
    assert NEEDS_REVIEW_NUMBERS == {65, 112, 193, 233, 348, 381, 399}
    assert needs_review(entry(65, "q?", "a")) and not needs_review(entry(66, "q?", "a"))


# ------------------------------------------------------------------ report + json
def test_report_and_entries_json():
    kb = parse_lines(SAMPLE_LINES)
    text = render_report(kb, pdf_name="x.pdf")
    assert "Entries parsed: **4**" in text and "Sections detected: **2**" in text
    assert "Q4: question does not end with '?'" in text
    assert "Q515" in text and "Q72" in text and "Q511" in text  # known contradiction section
    rows = entries_json(kb)
    assert (
        rows[0]["question_uz"] == "" and rows[2]["risk_tier"] == 3 and rows[0]["source_count"] == 4
    )
    json.dumps(rows, ensure_ascii=False)


# ------------------------------------------------------------------ ingest command
@pytest.mark.django_db
@pytest.mark.skipif(not PDF.exists(), reason="client PDF not present")
def test_ingest_kb_upserts_and_keeps_approvals(tmp_path, admin_user):
    from kb.seed import seed_kb_entries

    seed_kb_entries()
    q65 = KBEntry.objects.get(number=65)
    q65.approve(admin_user)
    KBEntry.objects.filter(number=9).update(active=False, answer_ru="edited")
    out = io.StringIO()
    call_command(
        "ingest_kb", report=tmp_path / "r.md", entries_json=tmp_path / "e.json", stdout=out
    )
    assert KBEntry.objects.count() == 624
    assert "611 created, 13 updated, 1 approved entries kept" in out.getvalue()
    q65.refresh_from_db()
    assert not q65.needs_review and q65.approved_by == admin_user  # approval survived
    q9 = KBEntry.objects.get(number=9)
    assert (
        q9.active is False and "честный специалист" in q9.answer_ru
    )  # active kept, text refreshed
    assert sorted(KBEntry.objects.filter(needs_review=True).values_list("number", flat=True)) == [
        112,
        193,
        233,
        348,
        381,
        399,
    ]
    report = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert "Sections detected: **9**" in report
    assert len(json.loads((tmp_path / "e.json").read_text(encoding="utf-8"))) == 624
    # second run: idempotent
    call_command(
        "ingest_kb",
        report=tmp_path / "r.md",
        entries_json=tmp_path / "e.json",
        stdout=io.StringIO(),
    )
    assert KBEntry.objects.count() == 624


@pytest.mark.django_db
def test_ingest_kb_dry_run_and_missing_pdf(tmp_path):
    from django.core.management.base import CommandError

    with pytest.raises(CommandError):
        call_command("ingest_kb", pdf=tmp_path / "nope.pdf")
    if PDF.exists():
        call_command(
            "ingest_kb",
            dry_run=True,
            report=tmp_path / "r.md",
            entries_json=tmp_path / "e.json",
            stdout=io.StringIO(),
        )
        assert KBEntry.objects.count() == 0 and (tmp_path / "r.md").exists()
