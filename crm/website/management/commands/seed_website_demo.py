"""Seed the website content from the client's own KB so the site can be demoed
(Phase 3b-2a). Every product-section paragraph and FAQ entry is a verbatim
``KBEntry.answer_ru`` (rule 7: no site copy invents product facts); the source
number is kept on each row. Uzbek text is taken only from an *approved* Uzbek KB
answer, so the Uzbek site stays empty until the KB review happens.

Nothing is approved or published unless ``--approve`` is given (the gate is the
admin's); even then the "how to take" section stays unapproved because the KB
contradicts itself on the daily dose (Q515 vs Q511 vs Q582–584, see
``kb/INGEST_REPORT.md``) — the client must state the regimen first.

Idempotent: rows are matched by section key / SKU / source number and updated.
"""

from __future__ import annotations

from itertools import chain

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from kb.models import KBEntry
from website.models import (
    FAQ,
    Product,
    ProductSection,
    ProductVariant,
    SectionKey,
    SiteSettings,
)

# TZ §7 sections 1–6 → the KB entries whose answers make up the text, in order.
SECTION_SOURCES: dict[str, list[int]] = {
    SectionKey.WHAT: [223, 224],
    SectionKey.WHO: [79, 162, 163],
    SectionKey.GOAL: [11, 3],
    SectionKey.COMPOSITION: [149, 146, 505, 620],
    SectionKey.COMPONENTS: [125, 124, 129, 130, 151, 168, 175],
    SectionKey.USAGE: [582, 583, 584],
}

# The component paragraphs read better with the component named first; the names are
# labels taken from the KB questions, not claims.
COMPONENT_LABELS: dict[int, str] = {
    125: "Quatrefolic®",
    124: "Коэнзим Q10",
    129: "L-карнитин",
    130: "Глутатион",
    151: "Цинк",
    168: "Витамин C",
    175: "Витамины B6 и B12",
}

# Answers that read as fragments on their own get their KB question as the lead-in
# (question and answer are both verbatim KB text).
QUESTION_LEAD = {79, 620}

# Sections that never get auto-approved (see the module docstring).
NEVER_APPROVE = {SectionKey.USAGE}

# FAQ page: factual / purchase entries (tier 1–2, not flagged) in display order.
FAQ_SOURCES: list[int] = [9, 616, 619, 622, 623, 617, 618, 169, 5, 4, 14, 16, 512, 513]

VARIANTS = [
    {"sku": "MF-180", "capsules": 180, "title_uz": "180 kapsula", "title_ru": "180 капсул"},
    {"sku": "MF-45", "capsules": 45, "title_uz": "45 kapsula", "title_ru": "45 капсул"},
]


class Command(BaseCommand):
    help = "Seed product sections, variants, FAQ and settings from the KB for a demo."

    def add_arguments(self, parser):
        parser.add_argument(
            "--approve",
            action="store_true",
            help="approve the seeded sections (except 'usage') and publish the Russian FAQ",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        approve: bool = options["approve"]
        wanted = set(chain.from_iterable(SECTION_SOURCES.values())) | set(FAQ_SOURCES)
        entries = {e.number: e for e in KBEntry.objects.filter(number__in=wanted)}
        missing = sorted(wanted - set(entries))
        if missing:
            self.stderr.write(f"KB entries missing (run ingest_kb first): {missing}")
            return

        product = Product.main()
        self._seed_sections(product, entries, approve)
        self._seed_variants(product)
        self._seed_faq(entries, approve)
        self._seed_settings(entries)
        state = "approved / published" if approve else "unapproved — approve in admin"
        self.stdout.write(
            f"seeded: {product.sections.count()} sections, {product.variants.count()} variants, "
            f"{FAQ.objects.filter(source_kb__in=FAQ_SOURCES).count()} FAQ entries ({state})"
        )

    # -- helpers -------------------------------------------------------------------

    @staticmethod
    def _paragraph(entry: KBEntry, lang: str, label: str | None) -> str:
        text = entry.answer_uz if lang == "uz" and entry.speakable_in("uz") else ""
        if lang == "ru":
            text = entry.answer_ru
        if not text:
            return ""
        if label:
            return f"{label}: {text}"
        if entry.number in QUESTION_LEAD:
            question = entry.question_uz if lang == "uz" else entry.question_ru
            return f"{question} {text}"
        return text

    def _seed_sections(self, product: Product, entries: dict[int, KBEntry], approve: bool) -> None:
        for key, numbers in SECTION_SOURCES.items():
            ru_parts = [self._paragraph(entries[n], "ru", COMPONENT_LABELS.get(n)) for n in numbers]
            uz_parts = [self._paragraph(entries[n], "uz", COMPONENT_LABELS.get(n)) for n in numbers]
            text_ru = "\n\n".join(p for p in ru_parts if p)
            # Uzbek only when every paragraph has an approved Uzbek answer (no mixing).
            text_uz = "\n\n".join(uz_parts) if all(uz_parts) else ""
            section, _created = ProductSection.objects.get_or_create(product=product, key=key)
            section.text_ru = text_ru
            section.text_uz = text_uz
            section.source_kb = numbers[0]
            if approve and key not in NEVER_APPROVE and not section.approved:
                section.approved = True
                section.approved_at = timezone.now()
            section.save()
            if key in NEVER_APPROVE:
                self.stdout.write(
                    f"section '{key}' left unapproved: the KB gives conflicting daily doses "
                    "(Q515 / Q511 / Q582–584) — client to state the regimen"
                )

    @staticmethod
    def _seed_variants(product: Product) -> None:
        for order, spec in enumerate(VARIANTS):
            ProductVariant.objects.update_or_create(
                sku=spec["sku"],
                defaults={**spec, "product": product, "order": order, "active": True},
            )
            # price stays NULL ("price on request") until the client names it (CLAUDE.md §13.7)

    @staticmethod
    def _seed_faq(entries: dict[int, KBEntry], approve: bool) -> None:
        for order, number in enumerate(FAQ_SOURCES):
            entry = entries[number]
            uz_ok = entry.speakable_in("uz")
            FAQ.objects.update_or_create(
                source_kb=number,
                defaults={
                    "question_ru": entry.question_ru,
                    "answer_ru": entry.answer_ru,
                    "question_uz": entry.question_uz if uz_ok else "",
                    "answer_uz": entry.answer_uz if uz_ok else "",
                    "order": order,
                    "published_ru": approve,
                    "published_uz": approve and uz_ok,
                },
            )

    @staticmethod
    def _seed_settings(entries: dict[int, KBEntry]) -> None:
        settings = SiteSettings.load()
        if not settings.delivery_text_ru:
            settings.delivery_text_ru = entries[623].answer_ru  # "how is the order delivered"
        settings.save()
