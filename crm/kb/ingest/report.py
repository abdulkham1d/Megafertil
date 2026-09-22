"""INGEST_REPORT.md / INGEST_REPORT_UZ.md and entries.json writers."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from kb.ingest.classify import NEEDS_REVIEW_NUMBERS, needs_review, risk_tier
from kb.ingest.parse import ParsedKB
from kb.ingest.parse_uz import ParsedUzKB

UZ_FIELDS = ("question_uz", "answer_uz", "uz_status")

EXPECTED_SECTIONS = 7  # CLAUDE.md section 9 says seven; the PDF is the ground truth

# Contradictions the owner asked to surface (docs/DECISIONS.md 2026-09-17).
KNOWN_CONTRADICTIONS: tuple[tuple[str, tuple[int, ...]], ...] = (
    (
        "Daily dose: Q515 says one capsule (or sachet) one to two times a day, while Q72 "
        "describes three capsules and Q511 says a 180-capsule pack lasts 30 days (six a day). "
        "The client must state the real regimen before any of these is spoken.",
        (515, 72, 511),
    ),
)


@dataclass(frozen=True)
class IngestStats:
    created: int = 0
    updated: int = 0
    skipped_review_reset: int = 0


@dataclass(frozen=True)
class UzIngestStats:
    filled: int = 0  # entries that had no Uzbek text
    replaced: int = 0  # drafts overwritten (--replace-drafts)
    kept_drafts: int = 0  # drafts left alone
    kept_approved: int = 0  # client-approved Uzbek text, never touched
    not_in_db: int = 0  # numbers in the PDF with no Russian entry


def entries_json(kb: ParsedKB, uz: dict[int, dict] | None = None) -> list[dict]:
    """Serialisable form used by kb/entries.json (the agent's offline KB). `uz` carries
    the Uzbek fields of a previous file by number: the Russian ingest never drops them."""
    uz = uz or {}
    return [
        {
            "number": e.number,
            "section": e.section,
            "question_ru": e.question,
            "answer_ru": e.answer,
            "question_uz": uz.get(e.number, {}).get("question_uz", ""),
            "answer_uz": uz.get(e.number, {}).get("answer_uz", ""),
            "uz_status": uz.get(e.number, {}).get("uz_status", "missing"),
            "risk_tier": risk_tier(e),
            "needs_review": needs_review(e),
            "active": True,
            "source_count": e.source_count,
        }
        for e in kb.entries
    ]


def read_entries_json(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def _dump_entries_json(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_entries_json(kb: ParsedKB, path: Path) -> None:
    uz = {row["number"]: {f: row.get(f, "") for f in UZ_FIELDS} for row in read_entries_json(path)}
    _dump_entries_json(entries_json(kb, uz), path)


def merge_uz_entries_json(uz_kb: ParsedUzKB, path: Path, replace_drafts: bool = False) -> int:
    """Put the Uzbek text into an existing entries.json as drafts, same rules as the
    database: approved text is kept, drafts only with `replace_drafts`. -> rows changed."""
    rows = read_entries_json(path)
    by_number = uz_kb.by_number
    changed = 0
    for row in rows:
        e = by_number.get(row["number"])
        status = row.get("uz_status", "missing")
        if e is None or status == "approved" or (status == "draft" and not replace_drafts):
            continue
        row.update(question_uz=e.question, answer_uz=e.answer, uz_status="draft")
        changed += 1
    if changed:
        _dump_entries_json(rows, path)
    return changed


def render_report(kb: ParsedKB, stats: IngestStats | None = None, pdf_name: str = "") -> str:
    by_number = kb.by_number
    tiers = Counter(risk_tier(e) for e in kb.entries)
    lines: list[str] = [
        "# KB ingest report",
        "",
        f"Generated {date.today().isoformat()} from `{pdf_name}` by `manage.py ingest_kb`.",
        "",
        "## Summary",
        "",
        f"- Entries parsed: **{len(kb.entries)}** (numbers {min(by_number) if by_number else 0}–"
        f"{max(by_number) if by_number else 0})",
        f"- Sections detected: **{len(kb.sections)}** (CLAUDE.md section 9 expected "
        f"{EXPECTED_SECTIONS}; the PDF's own `##` headers are authoritative)",
        f"- Risk tiers: tier 1 = {tiers[1]}, tier 2 = {tiers[2]}, tier 3 = {tiers[3]}",
        f"- needs_review on ingest: {sorted(NEEDS_REVIEW_NUMBERS)}",
        "- Uzbek fields (`question_uz`, `answer_uz`) left empty: no machine translation "
        "(CLAUDE.md section 9). The agent is Russian-only until the Uzbek KB is loaded.",
    ]
    if stats:
        lines.append(
            f"- Database: {stats.created} created, {stats.updated} updated, "
            f"{stats.skipped_review_reset} approved entries kept approved"
        )
    lines += ["", "## Sections", "", "| # | Section | Entries |", "|---|---|---|"]
    for i, s in enumerate(kb.sections, start=1):
        lines.append(f"| {i} | {s.title} | Q{s.first_number}–Q{s.last_number} |")

    lines += ["", "## Entries flagged needs_review (not spoken until approved in admin)", ""]
    for n in sorted(NEEDS_REVIEW_NUMBERS):
        e = by_number.get(n)
        if e is None:
            lines.append(f"- Q{n}: **not found in the PDF**")
            continue
        lines.append(f"- Q{n} (tier {risk_tier(e)}): {e.question} — _{e.answer}_")

    lines += ["", "## Parse problems", ""]
    if kb.problems:
        for p in kb.problems:
            label = f"Q{p.number}" if p.number is not None else "?"
            raw = f" — `{p.raw}`" if p.raw else ""
            lines.append(f"- {label}: {p.message}{raw}")
    else:
        lines.append("None: every entry matched `N. **question** answer`, numbering is contiguous.")

    lines += ["", "## Known contradictions in the source (client to resolve)", ""]
    for text, numbers in KNOWN_CONTRADICTIONS:
        lines.append(f"- {text}")
        for n in numbers:
            e = by_number.get(n)
            if e:
                lines.append(f"  - Q{n}: {e.question} — _{e.answer}_")

    lines += [
        "",
        "## Tier 3 entries (clinical claims — spoken only if the client keeps them)",
        "",
    ]
    for e in kb.entries:
        if risk_tier(e) == 3 and e.number not in NEEDS_REVIEW_NUMBERS:
            lines.append(f"- Q{e.number}: {e.question}")
    return "\n".join(lines) + "\n"


def render_uz_report(
    uz_kb: ParsedUzKB,
    ru_sections: list[tuple[str, int, int]],
    ru_by_number: dict[int, tuple[str, str]],
    stats: UzIngestStats | None = None,
    pdf_name: str = "",
) -> str:
    """INGEST_REPORT_UZ.md: what the Uzbek PDF contained, how it lines up with the Russian
    entries (`ru_sections` = (title, first, last), `ru_by_number` = number -> (question,
    answer)) and the Uzbek text of every entry on the review list, so the client can sign
    those off in both languages."""
    by_number = uz_kb.by_number
    lines: list[str] = [
        "# KB ingest report — Uzbek translation",
        "",
        f"Generated {date.today().isoformat()} from `{pdf_name}` by `manage.py ingest_kb_uz`.",
        "",
        "## Summary",
        "",
        f"- Entries parsed: **{len(uz_kb.entries)}**, sections: **{len(uz_kb.sections)}**"
        f" (TOC lists {len(uz_kb.toc)})",
        f"- Russian entries in the database: **{len(ru_by_number)}**",
        "- Loaded as **drafts** (`uz_status = draft`): nothing is spoken or shown in Uzbek "
        "until an admin approves the entry (CLAUDE.md rule 11). Client-approved Uzbek text "
        "is never overwritten.",
        "- Text kept verbatim: the translation writes oʻ/gʻ with ‘ (U+2018) and the tutuq "
        "belgisi with ’ (U+2019); the website copy uses ʻ (U+02BB). Normalising is a "
        "one-line change once the client states a preference.",
    ]
    if stats:
        lines.append(
            f"- Database: {stats.filled} filled, {stats.replaced} drafts replaced, "
            f"{stats.kept_drafts} drafts kept, {stats.kept_approved} approved kept, "
            f"{stats.not_in_db} numbers without a Russian entry"
        )
    lines += [
        "",
        "## Sections (Uzbek PDF vs Russian entries)",
        "",
        "| # | Uzbek section | Entries | Russian section | Entries | Match |",
        "|---|---|---|---|---|---|",
    ]
    for i, (uz, ru) in enumerate(zip(uz_kb.sections, ru_sections, strict=False), start=1):
        same = (uz.first_number, uz.last_number) == (ru[1], ru[2])
        lines.append(
            f"| {i} | {uz.title} | Q{uz.first_number}–Q{uz.last_number} | {ru[0]} | "
            f"Q{ru[1]}–Q{ru[2]} | {'yes' if same else '**no**'} |"
        )
    if len(uz_kb.sections) != len(ru_sections):
        lines.append(
            f"| | **{len(uz_kb.sections)} Uzbek sections vs {len(ru_sections)} Russian** | | | | |"
        )

    lines += ["", "## Review-list entries in Uzbek (approve together with the Russian text)", ""]
    for n in sorted(NEEDS_REVIEW_NUMBERS):
        e = by_number.get(n)
        if e is None:
            lines.append(f"- Q{n}: **not found in the Uzbek PDF**")
            continue
        ru_q = ru_by_number.get(n, ("", ""))[0]
        lines.append(f"- Q{n}: {e.question} — _{e.answer}_ (ru: {ru_q})")

    lines += ["", "## Parse problems", ""]
    if uz_kb.problems:
        for p in uz_kb.problems:
            label = f"Q{p.number}" if p.number is not None else "?"
            raw = f" — `{p.raw}`" if p.raw else ""
            lines.append(f"- {label}: {p.message}{raw}")
    else:
        lines.append(
            "None: every entry is `N. question` + `— answer`, numbering is contiguous and "
            "each section's count matches the table of contents."
        )
    return "\n".join(lines) + "\n"
