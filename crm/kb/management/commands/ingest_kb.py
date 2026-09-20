"""Ingest the client's KB PDF into KBEntry rows (upsert by number) and write the report.

    manage.py ingest_kb                       # default PDF: kb/source/Мега_фертил_624.pdf
    manage.py ingest_kb --pdf path/to.pdf --dry-run

Rules
- Upsert by `number`: the rows seeded by simulate_call are updated, never duplicated.
- `risk_tier` is recomputed on every ingest (derived from the text).
- `needs_review` is set for the owner's list, except for entries the client has already
  approved in admin (`approved_at` set) — approvals survive re-ingest.
- `review_note` is filled from the owner's list when empty; an admin's edit is kept.
- `active` and the Uzbek fields are never touched by ingest.
- Writes kb/INGEST_REPORT.md and kb/entries.json (the agent's offline copy).
"""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from kb.ingest.classify import needs_review, review_note, risk_tier
from kb.ingest.parse import parse_pdf
from kb.ingest.report import IngestStats, render_report, write_entries_json
from kb.models import KBEntry
from kb.retrieval import invalidate_lexeme_index

REPO_ROOT = Path(settings.BASE_DIR).parent
DEFAULT_PDF = REPO_ROOT / "kb" / "source" / "Мега_фертил_624.pdf"
REPORT_PATH = REPO_ROOT / "kb" / "INGEST_REPORT.md"
ENTRIES_PATH = REPO_ROOT / "kb" / "entries.json"


class Command(BaseCommand):
    help = "Parse the KB PDF, upsert KBEntry rows, write kb/INGEST_REPORT.md and kb/entries.json."

    def add_arguments(self, parser):
        parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
        parser.add_argument("--dry-run", action="store_true", help="parse and report only")
        parser.add_argument("--report", type=Path, default=REPORT_PATH)
        parser.add_argument("--entries-json", type=Path, default=ENTRIES_PATH)

    def handle(self, *args, **options):
        pdf: Path = options["pdf"]
        if not pdf.exists():
            raise CommandError(f"PDF not found: {pdf}")
        kb = parse_pdf(pdf)
        self.stdout.write(
            f"parsed {len(kb.entries)} entries, {len(kb.sections)} sections, "
            f"{len(kb.problems)} problems"
        )
        stats = None if options["dry_run"] else self.upsert(kb)
        invalidate_lexeme_index()
        options["report"].parent.mkdir(parents=True, exist_ok=True)
        options["report"].write_text(render_report(kb, stats, pdf.name), encoding="utf-8")
        write_entries_json(kb, options["entries_json"])
        self.stdout.write(f"report -> {options['report']}\nentries -> {options['entries_json']}")
        if stats:
            self.stdout.write(
                f"db: {stats.created} created, {stats.updated} updated, "
                f"{stats.skipped_review_reset} approved entries kept"
            )

    @transaction.atomic
    def upsert(self, kb) -> IngestStats:
        created = updated = kept = 0
        existing = {e.number: e for e in KBEntry.objects.all()}
        for parsed in kb.entries:
            flag = needs_review(parsed)
            row = existing.get(parsed.number)
            if row is None:
                KBEntry.objects.create(
                    number=parsed.number,
                    section=parsed.section,
                    question_ru=parsed.question,
                    answer_ru=parsed.answer,
                    risk_tier=risk_tier(parsed),
                    needs_review=flag,
                    review_note=review_note(parsed),
                    active=True,
                )
                created += 1
                continue
            if flag and row.approved_at is not None:
                flag = False  # the client already signed this one off in admin
                kept += 1
            row.section = parsed.section
            row.question_ru = parsed.question
            row.answer_ru = parsed.answer
            row.risk_tier = risk_tier(parsed)
            row.needs_review = flag
            if not row.review_note:  # an admin's own note is never overwritten
                row.review_note = review_note(parsed)
            row.save(
                update_fields=[
                    "section",
                    "question_ru",
                    "answer_ru",
                    "risk_tier",
                    "needs_review",
                    "review_note",
                ]
            )
            updated += 1
        return IngestStats(created=created, updated=updated, skipped_review_reset=kept)
