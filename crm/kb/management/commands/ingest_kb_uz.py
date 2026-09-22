"""Load the client's Uzbek translation of the KB into `question_uz` / `answer_uz`.

    manage.py ingest_kb_uz                  # default: kb/source/Mega_Fertil_624_savol_javob_UZ.pdf
    manage.py ingest_kb_uz --dry-run        # parse, compare with the Russian entries, report only
    manage.py ingest_kb_uz --replace-drafts # also overwrite Uzbek drafts typed in the CRM UI

Rules
- Entries are matched to the Russian rows by number; a number without a Russian entry is
  reported and skipped. Nothing is created here — `ingest_kb` (Russian) owns the rows.
- Every text lands as a **draft** through `KBEntry.save_uz_draft` (a `KBReviewEvent`
  without a user marks it as the ingest's): rule 11 — only an admin's approval in the CRM
  UI makes an entry speakable or visible in Uzbek. The Russian side is never touched.
- Client-approved Uzbek text (`uz_status = approved`) is never overwritten. Existing
  drafts are kept unless `--replace-drafts`.
- Parse problems block the write (the report is still written): never load a
  translation that did not line up.
- Writes kb/INGEST_REPORT_UZ.md and merges the drafts into kb/entries.json (the agent's
  offline copy), then invalidates the lexical index. Run `embed_kb --lang uz` afterwards.
"""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from kb.ingest.parse_uz import ParsedUzKB, parse_pdf
from kb.ingest.report import UzIngestStats, merge_uz_entries_json, render_uz_report
from kb.models import KBEntry, UzStatus
from kb.retrieval import invalidate_lexeme_index

REPO_ROOT = Path(settings.BASE_DIR).parent
DEFAULT_PDF = REPO_ROOT / "kb" / "source" / "Mega_Fertil_624_savol_javob_UZ.pdf"
REPORT_PATH = REPO_ROOT / "kb" / "INGEST_REPORT_UZ.md"
ENTRIES_PATH = REPO_ROOT / "kb" / "entries.json"


def russian_sections() -> list[tuple[str, int, int]]:
    """(title, first, last) of every section in the database, in number order."""
    out: list[tuple[str, int, int]] = []
    for number, title in KBEntry.objects.order_by("number").values_list("number", "section"):
        if out and out[-1][0] == title:
            out[-1] = (title, out[-1][1], number)
        else:
            out.append((title, number, number))
    return out


class Command(BaseCommand):
    help = "Load the Uzbek KB translation as drafts, write kb/INGEST_REPORT_UZ.md and entries.json."

    def add_arguments(self, parser):
        parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
        parser.add_argument("--dry-run", action="store_true", help="parse and report only")
        parser.add_argument(
            "--replace-drafts", action="store_true", help="overwrite existing Uzbek drafts"
        )
        parser.add_argument("--report", type=Path, default=REPORT_PATH)
        parser.add_argument("--entries-json", type=Path, default=ENTRIES_PATH)

    def handle(self, *args, **options):
        pdf: Path = options["pdf"]
        if not pdf.exists():
            raise CommandError(f"PDF not found: {pdf}")
        uz = parse_pdf(pdf)
        self.stdout.write(
            f"parsed {len(uz.entries)} entries, {len(uz.sections)} sections, "
            f"{len(uz.problems)} problems"
        )
        ru_rows = KBEntry.objects.values_list("number", "question_ru", "answer_ru")
        ru_by_number = {n: (q, a) for n, q, a in ru_rows}
        stats = None
        write = not options["dry_run"] and not uz.problems
        if write:
            stats = self.load(uz, options["replace_drafts"])
            invalidate_lexeme_index()
            merged = merge_uz_entries_json(uz, options["entries_json"], options["replace_drafts"])
            self.stdout.write(f"entries.json: {merged} rows updated -> {options['entries_json']}")
        options["report"].parent.mkdir(parents=True, exist_ok=True)
        options["report"].write_text(
            render_uz_report(uz, russian_sections(), ru_by_number, stats, pdf.name),
            encoding="utf-8",
        )
        self.stdout.write(f"report -> {options['report']}")
        if uz.problems and not options["dry_run"]:
            raise CommandError(
                f"{len(uz.problems)} parse problems — nothing written; see {options['report']}"
            )
        if stats:
            self.stdout.write(
                f"db: {stats.filled} filled, {stats.replaced} drafts replaced, "
                f"{stats.kept_drafts} drafts kept, {stats.kept_approved} approved kept, "
                f"{stats.not_in_db} not in db. Next: manage.py embed_kb --lang uz"
            )

    @transaction.atomic
    def load(self, uz: ParsedUzKB, replace_drafts: bool) -> UzIngestStats:
        filled = replaced = kept_drafts = kept_approved = not_in_db = 0
        rows = {e.number: e for e in KBEntry.objects.all()}
        for parsed in uz.entries:
            row = rows.get(parsed.number)
            if row is None:
                not_in_db += 1
                continue
            if row.uz_status == UzStatus.APPROVED:
                kept_approved += 1
                continue
            if row.uz_status == UzStatus.DRAFT and not replace_drafts:
                kept_drafts += 1
                continue
            replaced += row.uz_status == UzStatus.DRAFT
            filled += row.uz_status != UzStatus.DRAFT
            row.save_uz_draft(None, parsed.question, parsed.answer)
        return UzIngestStats(filled, replaced, kept_drafts, kept_approved, not_in_db)
