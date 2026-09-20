"""INGEST_REPORT.md and entries.json writers."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from kb.ingest.classify import NEEDS_REVIEW_NUMBERS, needs_review, risk_tier
from kb.ingest.parse import ParsedKB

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


def entries_json(kb: ParsedKB) -> list[dict]:
    """Serialisable form used by kb/entries.json (the agent's offline KB)."""
    return [
        {
            "number": e.number,
            "section": e.section,
            "question_ru": e.question,
            "answer_ru": e.answer,
            "question_uz": "",
            "answer_uz": "",
            "uz_status": "missing",
            "risk_tier": risk_tier(e),
            "needs_review": needs_review(e),
            "active": True,
            "source_count": e.source_count,
        }
        for e in kb.entries
    ]


def write_entries_json(kb: ParsedKB, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(entries_json(kb), ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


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
