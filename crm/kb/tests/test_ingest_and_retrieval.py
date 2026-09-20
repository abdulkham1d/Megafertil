from __future__ import annotations

import io
import json

import pytest
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.test import override_settings

from kb.ingest.classify import NEEDS_REVIEW_NUMBERS, needs_review, risk_tier
from kb.ingest.parse import ParsedEntry, Problem, parse_entry, parse_lines, parse_pdf
from kb.ingest.report import entries_json, render_report
from kb.models import KBEntry
from kb.retrieval import LexemeIndex, fuse, parse_lexemes, scale_cosine, search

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


# ------------------------------------------------------------------ retrieval fusion
@override_settings(KB_RETRIEVAL_COS_LO=0.8, KB_RETRIEVAL_COS_HI=0.9)
def test_scaling_and_fusion():
    assert scale_cosine(0.8) == 0.0 and scale_cosine(0.9) == 1.0
    assert scale_cosine(0.85) == pytest.approx(0.5)
    assert scale_cosine(0.99) == 1.0 and scale_cosine(0.5) == 0.0
    assert fuse(1.0, 0.0) == 1.0 and fuse(0.0, 1.0) == 1.0 and fuse(0.0, 0.0) == 0.0
    assert fuse(0.5, 0.5) == pytest.approx(0.75)
    assert fuse(0.9, 0.2) > 0.9


def test_parse_lexemes():
    assert parse_lexemes("'мег':4 'нужн':1 'обо':6") == {"мег", "нужн", "обо"}
    assert parse_lexemes("'нужн' & 'принима' & 'мег'") == {"нужн", "принима", "мег"}
    assert parse_lexemes("") == frozenset()


def test_lexeme_index_scores_coverage_with_idf():
    docs = {
        1: frozenset({"как", "правильн", "принима", "мег", "ферт"}),
        2: frozenset({"сколк", "времен", "принима", "мег", "ферт", "первичн", "бесплод"}),
        3: frozenset({"как", "хран", "препарат"}),
    }
    index = LexemeIndex(docs)
    q = frozenset({"как", "принима", "мег", "ферт"})
    ranked = index.rank(q, 3)
    assert list(ranked) == [1, 2, 3]  # the short exact-ish question beats the long partial one
    assert ranked[1] > 0.75 and ranked[2] < ranked[1]
    assert index.score(frozenset(), 1) == 0.0 and index.score(q, 99) == 0.0
    # brand lexemes present in most questions weigh less than a rare one
    assert index.idf["мег"] < index.idf["хран"]


@pytest.mark.django_db
def test_search_empty_query_and_sqlite_guard():
    assert search("   ", "ru") == []
    if connection.vendor != "postgresql":
        pytest.skip("hybrid search needs PostgreSQL (covered in the compose verification)")


@pytest.mark.django_db
def test_kb_status_and_entry_endpoints(api_client, kb_entries):
    r = api_client.get("/api/kb/status")
    assert r.status_code == 200
    body = r.json()
    assert (
        body["entries"] == 13
        and body["speakable"] == 12
        and body["languages"] == {"ru": 12, "uz": 0}
    )
    r = api_client.get("/api/kb/entries/9")
    assert r.status_code == 200 and r.json()["number"] == 9 and r.json()["answer_ru"]
    assert api_client.get("/api/kb/entries/9999").status_code == 404


@pytest.mark.django_db
def test_kb_search_endpoint_uses_search(api_client, kb_entries, monkeypatch):
    from kb import api as kb_api
    from kb.retrieval import Hit

    seen = {}

    def fake_search(query, lang, top_k, *, include_review=False):
        seen["include_review"] = include_review
        return [
            Hit(
                entry_id=1,
                number=511,
                lang=lang,
                question="q",
                answer="a",
                section="",
                risk_tier=1,
                needs_review=False,
                active=True,
                score=0.91,
                vec_score=0.8,
                fts_score=0.6,
                cosine=0.944,
            )
        ]

    monkeypatch.setattr(kb_api, "search", fake_search)
    r = api_client.post(
        "/api/kb/search",
        data=json.dumps({"query": "капсулы", "lang": "ru"}),
        content_type="application/json",
    )
    assert r.status_code == 200 and r.json()[0]["number"] == 511 and r.json()[0]["score"] == 0.91
    assert r.json()[0]["cosine"] == 0.944 and seen["include_review"] is False
    r = api_client.post(
        "/api/kb/search",
        data=json.dumps({"query": "капсулы", "lang": "ru", "include_review": True}),
        content_type="application/json",
    )
    assert r.status_code == 200 and seen["include_review"] is True  # diagnostic flag
    r = api_client.post(
        "/api/kb/search",
        data=json.dumps({"query": "", "lang": "ru"}),
        content_type="application/json",
    )
    assert r.status_code == 422
