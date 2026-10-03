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
    BlockKind,
    Product,
    ProductBlock,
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
# The same names on the Uzbek page (the product block titles): an Uzbek paragraph never
# starts with a Russian label (owner, 2026-10-02).
COMPONENT_LABELS_UZ: dict[int, str] = {
    125: "Quatrefolic®",
    124: "Koenzim Q10",
    129: "L-karnitin",
    130: "Glutation",
    151: "Rux",
    168: "C vitamini",
    175: "B6 va B12 vitaminlari",
}

# Answers that read as fragments on their own get their KB question as the lead-in
# (question and answer are both verbatim KB text).
QUESTION_LEAD = {79, 620, 213, 161, 123, 226, 451, 14, 122, 235}

# Sections that never get auto-approved (see the module docstring).
NEVER_APPROVE = {SectionKey.USAGE}

# Product storytelling blocks (design iteration 2026-09-20), in page order. Each block is
# the verbatim answers of its sources; titles are the labels the site shows.
BLOCK_SOURCES: list[dict] = [
    {
        "kind": BlockKind.MECHANISM,
        "slug": "capsules",
        "ru": "Три капсулы в день",
        "uz": "Kuniga uch kapsula",
        "sources": [72, 213],
    },
    {
        "kind": BlockKind.MECHANISM,
        "slug": "synergy",
        "ru": "Принцип синергии",
        "uz": "Sinergiya tamoyili",
        "sources": [179, 230, 239],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "quatrefolic",
        "ru": "Quatrefolic®",
        "uz": "Quatrefolic®",
        "sources": [125, 146, 505, 620],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "coq10",
        "ru": "Коэнзим Q10",
        "uz": "Koenzim Q10",
        "sources": [124],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "l-carnitine",
        "ru": "L-карнитин",
        "uz": "L-karnitin",
        "sources": [129],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "glutathione",
        "ru": "Глутатион",
        "uz": "Glutation",
        "sources": [130],
    },
    {"kind": BlockKind.COMPONENT, "slug": "zinc", "ru": "Цинк", "uz": "Rux", "sources": [151]},
    {
        "kind": BlockKind.COMPONENT,
        "slug": "vitamin-c",
        "ru": "Витамин C",
        "uz": "C vitamini",
        "sources": [168],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "b6-b12",
        "ru": "Витамины B6 и B12",
        "uz": "B6 va B12 vitaminlari",
        "sources": [175],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "vitamin-e",
        "ru": "Витамин E",
        "uz": "E vitamini",
        "sources": [131],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "l-arginine",
        "ru": "L-аргинин",
        "uz": "L-arginin",
        "sources": [137],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "omega-3",
        "ru": "Омега-3",
        "uz": "Omega-3",
        "sources": [153],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "melatonin",
        "ru": "Мелатонин",
        "uz": "Melatonin",
        "sources": [155],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "magnesium",
        "ru": "Магний",
        "uz": "Magniy",
        "sources": [157],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "inositol",
        "ru": "Инозитол",
        "uz": "Inozitol",
        "sources": [166],
    },
    {
        "kind": BlockKind.COMPONENT,
        "slug": "vitamin-d3",
        "ru": "Витамин D3",
        "uz": "D3 vitamini",
        "sources": [167],
    },
    {
        "kind": BlockKind.COMPARISON,
        "slug": "folic-acid",
        "ru": "Фолиевая кислота или Quatrefolic®",
        "uz": "Foliy kislotasi yoki Quatrefolic®",
        "sources": [161, 224, 174, 235],
    },
    {
        "kind": BlockKind.AUDIENCE,
        "slug": "men",
        "ru": "Для мужчин",
        "uz": "Erkaklar uchun",
        "sources": [162, 123],
    },
    {
        "kind": BlockKind.AUDIENCE,
        "slug": "women",
        "ru": "Для женщин",
        "uz": "Ayollar uchun",
        "sources": [163, 226],
    },
    {
        "kind": BlockKind.AUDIENCE,
        "slug": "couples",
        "ru": "Для пар",
        "uz": "Juftliklar uchun",
        "sources": [10],
    },
    {
        "kind": BlockKind.COURSE,
        "slug": "course",
        "ru": "Длительность курса",
        "uz": "Kurs davomiyligi",
        "sources": [3, 451],
    },
    {
        "kind": BlockKind.COURSE,
        "slug": "dose",
        "ru": "Суточная доза",
        "uz": "Kunlik doza",
        "sources": [515, 511, 582, 583, 584],
    },
    {
        "kind": BlockKind.SAFETY,
        "slug": "safety",
        "ru": "Безопасность",
        "uz": "Xavfsizlik",
        "sources": [616, 169, 14, 122, 128],
    },
]

# Blocks the client must decide on in writing: never approved by the seed.
NEVER_APPROVE_BLOCKS: dict[str, str] = {
    "couples": 'Q10 is a tier-3 claim ("doubles the chances"); the client approves or rewrites it.',
    "dose": "The KB contradicts itself on the daily dose (Q515: 1 capsule 1-2x/day; Q511: 180 "
    "capsules = 30 days; Q582-584: three capsules a day). The client states the regimen.",
}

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
        wanted |= set(chain.from_iterable(spec["sources"] for spec in BLOCK_SOURCES))
        entries = {e.number: e for e in KBEntry.objects.filter(number__in=wanted)}
        missing = sorted(wanted - set(entries))
        if missing:
            self.stderr.write(f"KB entries missing (run ingest_kb first): {missing}")
            return
        blocked = sorted(n for n, e in entries.items() if not e.speakable_in("ru"))
        if blocked:
            # a source that is flagged needs_review or inactive must never be seeded (rule 7)
            self.stderr.write(f"KB entries not speakable (needs_review / inactive): {blocked}")
            return

        product = Product.main()
        self._seed_sections(product, entries, approve)
        self._seed_blocks(product, entries, approve)
        self._seed_variants(product)
        self._seed_faq(entries, approve)
        self._seed_settings(entries)
        state = "approved / published" if approve else "unapproved — approve in admin"
        self.stdout.write(
            f"seeded: {product.sections.count()} sections, {product.blocks.count()} blocks, "
            f"{product.variants.count()} variants, "
            f"{FAQ.objects.filter(source_kb__in=FAQ_SOURCES).count()} FAQ entries ({state})"
        )

    # -- helpers -------------------------------------------------------------------

    @staticmethod
    def _paragraph(entry: KBEntry, lang: str, label: str | None) -> str:
        # rule 7 in both languages: needs_review / inactive entries never reach the site
        text = entry.answer_uz if lang == "uz" and entry.speakable_in("uz") else ""
        if lang == "ru":
            text = entry.answer_ru if entry.speakable_in("ru") else ""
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
            uz_parts = [
                self._paragraph(entries[n], "uz", COMPONENT_LABELS_UZ.get(n)) for n in numbers
            ]
            text_ru = "\n\n".join(p for p in ru_parts if p)
            # Uzbek only when every paragraph has an approved Uzbek answer (no mixing).
            text_uz = "\n\n".join(uz_parts) if all(uz_parts) else ""
            section, _created = ProductSection.objects.get_or_create(product=product, key=key)
            voided = section.approved and (section.text_ru, section.text_uz) != (text_ru, text_uz)
            if voided:
                self._void_approval(section, f"section '{key}'")
            section.text_ru = text_ru
            section.text_uz = text_uz
            section.source_kb = numbers[0]
            if approve and key not in NEVER_APPROVE and not section.approved and not voided:
                section.approved = True
                section.approved_at = timezone.now()
            section.save()
            if key in NEVER_APPROVE:
                self.stdout.write(
                    f"section '{key}' left unapproved: the KB gives conflicting daily doses "
                    "(Q515 / Q511 / Q582–584) — client to state the regimen"
                )

    def _seed_blocks(self, product: Product, entries: dict[int, KBEntry], approve: bool) -> None:
        for order, spec in enumerate(BLOCK_SOURCES):
            ru_parts = [self._paragraph(entries[n], "ru", None) for n in spec["sources"]]
            uz_parts = [self._paragraph(entries[n], "uz", None) for n in spec["sources"]]
            note = NEVER_APPROVE_BLOCKS.get(spec["slug"], "")
            text_ru = "\n\n".join(p for p in ru_parts if p)
            text_uz = "\n\n".join(uz_parts) if all(uz_parts) else ""
            block, created = ProductBlock.objects.get_or_create(
                product=product, slug=spec["slug"], defaults={"kind": spec["kind"]}
            )
            voided = block.approved and (block.text_ru, block.text_uz) != (text_ru, text_uz)
            if voided:
                self._void_approval(block, f"block '{spec['slug']}'")
            block.kind = spec["kind"]
            block.order = order
            block.title_ru = spec["ru"]
            block.title_uz = spec["uz"]
            block.text_ru = text_ru
            block.text_uz = text_uz
            block.source_kb = list(spec["sources"])
            # a note typed by a reviewer in the admin is never overwritten
            if created or not block.review_note:
                block.review_note = note
            # a changed text is never re-approved by the same run: the client re-reads it
            if approve and not note and not block.approved and not voided:
                block.approved = True
                block.approved_at = timezone.now()
            block.save()
            if note:
                self.stdout.write(f"block '{spec['slug']}' left unapproved: {note}")

    def _void_approval(self, row, label: str) -> None:
        """The KB text behind an approved row changed: the client signs off again."""
        row.approved = False
        row.approved_by = None
        row.approved_at = None
        self.stdout.write(f"{label}: text changed since approval, approval voided")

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
