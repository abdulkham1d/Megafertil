"""The Uzbek translation ingest: parser for the client's `savol-javob` PDF, drafts only in
the database (approved text untouched, drafts kept unless asked), entries.json merge, and
the Russian ingest never dropping the Uzbek fields again."""

from __future__ import annotations

import json

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command

from kb.ingest.parse import ParsedEntry, ParsedKB
from kb.ingest.parse_uz import parse_lines, parse_pdf
from kb.ingest.report import merge_uz_entries_json, write_entries_json
from kb.models import KBEntry, KBReviewEvent, ReviewAction, UzStatus

PDF = settings.BASE_DIR.parent / "kb" / "source" / "Mega_Fertil_624_savol_javob_UZ.pdf"

SAMPLE_LINES = [
    "MEGA FERTIL",
    "624 ta savol va javob",
    "Mundarija",
    "1.  Xizmat va konsultatsiya (2 ta savol)",
    "2.  Qabul va dozalar (1 ta savol)",
    "Xizmat va konsultatsiya",
    "1. Konsultatsiyalarni kim",
    "o‘tkazadi?",
    "— Sertifikatlangan",
    "mutaxassislar.",
    "Mega Fertil — savol-javoblar to‘plami        2",
    "2. Kurslar orasida tanaffus kerakmi?",
    "— Yo‘q: 1. birinchi, 2. ikkinchi — tanaffussiz.",
    "Qabul va dozalar",
    "3. Bitta qadoq necha kunga yetadi?",
    "— 30 kunga.",
    "Jami takrorlarsiz: 3 ta savol va javob.",
]


# ------------------------------------------------------------------ parser
def test_parse_lines_skips_the_toc_joins_wraps_and_keeps_lists_inside_answers():
    kb = parse_lines(SAMPLE_LINES)
    assert not kb.problems
    assert [e.number for e in kb.entries] == [1, 2, 3]
    assert [(t.title, t.count) for t in kb.toc] == [
        ("Xizmat va konsultatsiya", 2),
        ("Qabul va dozalar", 1),
    ]
    e1 = kb.by_number[1]
    assert e1.question == "Konsultatsiyalarni kim o‘tkazadi?"
    assert e1.answer == "Sertifikatlangan mutaxassislar."
    assert e1.section == "Xizmat va konsultatsiya"
    # "1. birinchi, 2. ikkinchi" inside an answer is text, not new entries
    assert kb.by_number[2].answer == "Yo‘q: 1. birinchi, 2. ikkinchi — tanaffussiz."
    assert [(s.title, s.first_number, s.last_number) for s in kb.sections] == [
        ("Xizmat va konsultatsiya", 1, 2),
        ("Qabul va dozalar", 3, 3),
    ]


def test_parse_lines_reports_gaps_missing_answers_and_toc_mismatch():
    lines = [
        "1.  A (2 ta savol)",
        "A",
        "1. Savol?",
        "— Javob.",
        "3. Javobsiz savol?",
        "4. Savol belgisiz",
        "— Javob.",
        "Jami takrorlarsiz",
    ]
    kb = parse_lines(lines)
    messages = {(p.number, p.message.split(" ")[0]) for p in kb.problems}
    assert (2, "entry") in messages  # gap
    assert (3, "no") in messages  # no answer line
    assert (4, "question") in messages  # no '?'
    assert any("TOC says 2" in p.message for p in kb.problems)
    assert [e.number for e in kb.entries] == [1, 4]


@pytest.mark.skipif(not PDF.exists(), reason="client Uzbek PDF not present")
def test_parse_real_uzbek_pdf_lines_up_with_the_russian_sections():
    kb = parse_pdf(PDF)
    assert len(kb.entries) == 624 and not kb.problems
    assert [(s.first_number, s.last_number) for s in kb.sections] == [
        (1, 120), (121, 239), (240, 279), (280, 316), (317, 403),
        (404, 484), (485, 510), (511, 615), (616, 624),
    ]  # fmt: skip
    assert kb.by_number[9].question == "Siz homiladorlikni kafolatlaysizmi?"
    assert kb.by_number[511].question == "Bitta qadoq (180 kapsula) necha kunga yetadi?"


# ------------------------------------------------------------------ command
def write_sample_pdf_lines(monkeypatch, lines: list[str]) -> None:
    """The command parses a PDF; tests feed lines instead of a real file."""
    import kb.management.commands.ingest_kb_uz as cmd

    monkeypatch.setattr(cmd, "parse_pdf", lambda _path: parse_lines(lines))


def numbered(count: int) -> list[str]:
    """A PDF of `count` contiguous entries in one section."""
    lines = [f"1.  Bo‘lim ({count} ta savol)", "Bo‘lim"]
    for n in range(1, count + 1):
        lines += [f"{n}. Savol {n}?", f"— Javob {n}."]
    return lines


@pytest.fixture
def rows(db) -> dict[int, KBEntry]:
    """Six Russian entries Q1–Q6 (the seed's numbers are sparse; the parser wants a
    contiguous sequence): Q2 has a consultant's draft, Q3 a client-approved text."""
    entries = {
        n: KBEntry.objects.create(
            number=n, section="S", question_ru=f"Вопрос {n}?", answer_ru="Ответ."
        )
        for n in range(1, 7)
    }
    q2 = entries[2]
    q2.question_uz, q2.answer_uz, q2.uz_status = "Qoralama?", "Qoralama.", UzStatus.DRAFT
    q2.save()
    q3 = entries[3]
    q3.question_uz, q3.answer_uz, q3.uz_status = "Tasdiq?", "Tasdiq.", UzStatus.APPROVED
    q3.save()
    return entries


def test_command_loads_drafts_keeps_approved_and_existing_drafts(rows, monkeypatch, tmp_path):
    write_sample_pdf_lines(monkeypatch, numbered(7))  # Q7 has no Russian row
    entries_json = tmp_path / "entries.json"
    entries_json.write_text(
        json.dumps([{"number": 1, "uz_status": "missing"}, {"number": 3, "uz_status": "approved"}]),
        encoding="utf-8",
    )

    call_command(
        "ingest_kb_uz", pdf=PDF, report=tmp_path / "r.md", entries_json=entries_json, verbosity=0
    )

    q1 = KBEntry.objects.get(number=1)
    assert (q1.question_uz, q1.answer_uz, q1.uz_status) == ("Savol 1?", "Javob 1.", UzStatus.DRAFT)
    assert q1.uz_approved_at is None and not q1.speakable_in("uz")
    assert q1.question_ru == "Вопрос 1?"  # the Russian side is untouched
    assert KBEntry.objects.get(number=2).answer_uz == "Qoralama."
    q3 = KBEntry.objects.get(number=3)
    assert q3.answer_uz == "Tasdiq." and q3.uz_status == UzStatus.APPROVED
    # every load is a review event without a user (the ingest), not a silent write
    events = KBReviewEvent.objects.filter(action=ReviewAction.SAVE_UZ_DRAFT)
    assert events.count() == 4 and not events.exclude(user=None).exists()

    by_number = {r["number"]: r for r in json.loads(entries_json.read_text(encoding="utf-8"))}
    assert by_number[1]["uz_status"] == "draft" and by_number[1]["answer_uz"] == "Javob 1."
    assert by_number[3]["uz_status"] == "approved" and "answer_uz" not in by_number[3]

    report = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert "4 filled, 0 drafts replaced, 1 drafts kept, 1 approved kept, 1 numbers" in report
    assert "| 1 | Bo‘lim | Q1–Q7 | S | Q1–Q6 | **no** |" in report
    assert "Q65: **not found in the Uzbek PDF**" in report


def test_command_replace_drafts_flag_and_dry_run(rows, monkeypatch, tmp_path):
    write_sample_pdf_lines(monkeypatch, numbered(6))

    call_command(
        "ingest_kb_uz", pdf=PDF, dry_run=True, report=tmp_path / "r.md",
        entries_json=tmp_path / "e.json", verbosity=0,
    )  # fmt: skip
    assert KBEntry.objects.get(number=1).uz_status == UzStatus.MISSING
    assert (tmp_path / "r.md").exists() and not (tmp_path / "e.json").exists()

    call_command(
        "ingest_kb_uz", pdf=PDF, replace_drafts=True, report=tmp_path / "r.md",
        entries_json=tmp_path / "e.json", verbosity=0,
    )  # fmt: skip
    q2 = KBEntry.objects.get(number=2)
    assert q2.answer_uz == "Javob 2." and q2.uz_status == UzStatus.DRAFT
    assert KBEntry.objects.get(number=3).answer_uz == "Tasdiq."  # approved still untouched


def test_command_refuses_to_write_when_the_pdf_did_not_parse_cleanly(rows, monkeypatch, tmp_path):
    write_sample_pdf_lines(monkeypatch, ["1.  Bo‘lim (1 ta savol)", "Bo‘lim", "3. Savol?", "— J."])
    with pytest.raises(CommandError, match="parse problems"):
        call_command(
            "ingest_kb_uz", pdf=PDF, report=tmp_path / "r.md",
            entries_json=tmp_path / "e.json", verbosity=0,
        )  # fmt: skip
    assert KBEntry.objects.get(number=3).uz_status == UzStatus.APPROVED
    assert KBEntry.objects.get(number=1).uz_status == UzStatus.MISSING  # nothing loaded
    assert "missing from the sequence" in (tmp_path / "r.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------ entries.json
def test_russian_entries_json_keeps_the_uzbek_fields(tmp_path):
    path = tmp_path / "entries.json"
    ru = ParsedKB(entries=[ParsedEntry(1, "S", "Вопрос?", "Ответ.", None)])
    write_entries_json(ru, path)
    uz = parse_lines(["1.  S (1 ta savol)", "S", "1. Savol?", "— Javob."])
    assert merge_uz_entries_json(uz, path) == 1
    write_entries_json(ru, path)  # a Russian re-ingest
    row = json.loads(path.read_text(encoding="utf-8"))[0]
    assert (row["question_uz"], row["answer_uz"], row["uz_status"]) == ("Savol?", "Javob.", "draft")
    assert merge_uz_entries_json(uz, path) == 0  # drafts are not rewritten without the flag
