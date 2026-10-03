"""`seed_website_demo`: verbatim KB text, gates honoured, idempotent."""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command

from kb.models import KBEntry, UzStatus
from website.management.commands.seed_website_demo import (
    BLOCK_SOURCES,
    FAQ_SOURCES,
    SECTION_SOURCES,
)
from website.models import FAQ, Product, ProductSection, ProductVariant, SectionKey

pytestmark = pytest.mark.django_db


@pytest.fixture
def kb_entries() -> dict[int, KBEntry]:
    numbers = {n for nums in SECTION_SOURCES.values() for n in nums} | set(FAQ_SOURCES)
    numbers |= {n for spec in BLOCK_SOURCES for n in spec["sources"]}
    rows = {}
    for n in sorted(numbers):
        rows[n] = KBEntry.objects.create(
            number=n, section="s", question_ru=f"Вопрос {n}?", answer_ru=f"Ответ {n}."
        )
    # one entry with an approved Uzbek text, the rest without
    e = rows[9]
    e.question_uz = "Savol 9?"
    e.answer_uz = "Javob 9."
    e.uz_status = UzStatus.APPROVED
    e.save()
    return rows


def run(*args: str) -> str:
    out = StringIO()
    call_command("seed_website_demo", *args, stdout=out, stderr=out)
    return out.getvalue()


def test_without_approve_nothing_is_public(kb_entries):
    out = run()
    assert "unapproved" in out
    product = Product.main()
    assert product.sections.count() == len(SECTION_SOURCES)
    assert not product.sections.filter(approved=True).exists()
    assert not FAQ.objects.filter(published_ru=True).exists()
    assert ProductVariant.objects.filter(active=True).count() == 2
    assert all(v.price is None for v in ProductVariant.objects.all())


def test_text_is_verbatim_kb_and_uz_only_when_approved(kb_entries):
    run("--approve")
    what = ProductSection.objects.get(key=SectionKey.WHAT)
    assert what.text_ru == "Ответ 223.\n\nОтвет 224."
    assert what.text_uz == ""  # no approved Uzbek answers for these entries
    assert what.source_kb == 223
    components = ProductSection.objects.get(key=SectionKey.COMPONENTS)
    assert components.text_ru.startswith("Quatrefolic®: Ответ 125.")
    who = ProductSection.objects.get(key=SectionKey.WHO)
    assert who.text_ru.startswith("Вопрос 79? Ответ 79.")  # fragment answers keep their question
    faq9 = FAQ.objects.get(source_kb=9)
    assert (faq9.question_ru, faq9.answer_ru) == ("Вопрос 9?", "Ответ 9.")
    assert faq9.published_ru and faq9.published_uz and faq9.answer_uz == "Javob 9."
    faq616 = FAQ.objects.get(source_kb=616)
    assert faq616.published_ru and not faq616.published_uz and faq616.answer_uz == ""


def test_usage_never_auto_approved_and_rerun_is_idempotent(kb_entries):
    out = run("--approve")
    assert "left unapproved" in out
    usage = ProductSection.objects.get(key=SectionKey.USAGE)
    assert usage.approved is False
    approved = ProductSection.objects.filter(approved=True).values_list("key", flat=True)
    assert set(approved) == set(SECTION_SOURCES) - {SectionKey.USAGE}
    run("--approve")
    assert Product.objects.count() == 1
    assert ProductSection.objects.count() == len(SECTION_SOURCES)
    assert FAQ.objects.count() == len(FAQ_SOURCES)
    assert ProductVariant.objects.count() == 2


def test_missing_kb_entries_abort():
    KBEntry.objects.create(number=9, question_ru="q", answer_ru="a")  # everything else absent
    out = run("--approve")
    assert "missing" in out and "223" in out
    assert not ProductSection.objects.exists()


def test_uzbek_component_labels_are_uzbek(kb_entries):
    """An Uzbek paragraph never starts with a Russian ingredient name (owner, 2026-10-02:
    "Коэнзим Q10:" and "Цинк:" were shown on the Uzbek product page)."""
    for n in SECTION_SOURCES[SectionKey.COMPONENTS]:
        e = kb_entries[n]
        e.question_uz, e.answer_uz, e.uz_status = f"Savol {n}?", f"Javob {n}.", UzStatus.APPROVED
        e.save()
    run("--approve")
    components = ProductSection.objects.get(key=SectionKey.COMPONENTS)
    assert "Koenzim Q10: Javob 124." in components.text_uz
    assert "Rux: Javob 151." in components.text_uz
    assert not any("Ѐ" <= ch <= "ӿ" for ch in components.text_uz)
