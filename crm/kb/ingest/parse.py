"""Parse the client's KB PDF into structured entries.

Document shape (Markdown exported to PDF):

    Сервис, консультация и маршрутизация к врачу        <- first section title (bold)
    1. **Question?** Answer text. _(в 4/4 файлах)_        <- entry, wrapped over lines
    ...
    ## Next section title                                <- section header
    ...
    ---
    _Итого без дублей: 624 вопросов и ответов ..._       <- trailer, ignored

The `_(в k/4 файлах)_` suffix is the client's own de-duplication note (how many of
their four source files contained the entry); it is kept as `source_count`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

ENTRY_START_RE = re.compile(r"^(\d{1,3})\.\s+\*\*")
ENTRY_RE = re.compile(r"^(\d{1,3})\.\s+\*\*(.+?)\*\*\s*(.*)$", re.DOTALL)
HEADER_RE = re.compile(r"^##\s+(.+)$")
SOURCE_NOTE_RE = re.compile(r"\s*_\(в\s+(\d)/4\s+файлах\)_\s*$")
TRAILER_RE = re.compile(r"^(---|_Итого)")
WS_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class ParsedEntry:
    number: int
    section: str
    question: str
    answer: str
    source_count: int | None


@dataclass(frozen=True)
class Section:
    title: str
    first_number: int
    last_number: int


@dataclass(frozen=True)
class Problem:
    number: int | None
    message: str
    raw: str = ""


@dataclass
class ParsedKB:
    entries: list[ParsedEntry] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)

    @property
    def by_number(self) -> dict[int, ParsedEntry]:
        return {e.number: e for e in self.entries}


def extract_lines(pdf_path: Path) -> list[str]:
    """Text lines of the PDF in reading order (pypdf layout mode keeps line breaks)."""
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    lines: list[str] = []
    for page in reader.pages:
        text = page.extract_text(extraction_mode="layout") or ""
        lines.extend(line.strip() for line in text.splitlines())
    return [line for line in lines if line]


def _split_blocks(lines: list[str]) -> list[tuple[str, str]]:
    """-> [(kind, text)] with kind in {"section", "entry"}; wrapped lines are joined."""
    blocks: list[tuple[str, str]] = []
    current: list[str] | None = None
    seen_entry = False
    for line in lines:
        if TRAILER_RE.match(line):
            break
        header = HEADER_RE.match(line)
        if header:
            if current:
                blocks.append(("entry", " ".join(current)))
                current = None
            blocks.append(("section", header.group(1).strip()))
            continue
        if ENTRY_START_RE.match(line):
            if current:
                blocks.append(("entry", " ".join(current)))
            current = [line]
            seen_entry = True
            continue
        if current is None:
            if not seen_entry:
                blocks.append(("section", line))  # the bold title before entry 1
            continue
        current.append(line)
    if current:
        blocks.append(("entry", " ".join(current)))
    return blocks


def parse_entry(raw: str, section: str) -> ParsedEntry | Problem:
    text = WS_RE.sub(" ", raw).strip()
    m = ENTRY_RE.match(text)
    if not m:
        return Problem(None, "entry does not match 'N. **question** answer'", text[:120])
    number = int(m.group(1))
    question = WS_RE.sub(" ", m.group(2)).strip()
    rest = m.group(3).strip()
    source_count: int | None = None
    note = SOURCE_NOTE_RE.search(rest)
    if note:
        source_count = int(note.group(1))
        rest = rest[: note.start()].strip()
    if not question:
        return Problem(number, "empty question", text[:120])
    if not rest:
        return Problem(number, "empty answer", text[:120])
    return ParsedEntry(number, section, question, rest, source_count)


def parse_lines(lines: list[str]) -> ParsedKB:
    kb = ParsedKB()
    section = ""
    section_first: int | None = None
    section_last: int | None = None

    def close_section() -> None:
        if section and section_first is not None and section_last is not None:
            kb.sections.append(Section(section, section_first, section_last))

    for kind, text in _split_blocks(lines):
        if kind == "section":
            close_section()
            section, section_first, section_last = text, None, None
            continue
        parsed = parse_entry(text, section)
        if isinstance(parsed, Problem):
            kb.problems.append(parsed)
            continue
        kb.entries.append(parsed)
        section_first = parsed.number if section_first is None else section_first
        section_last = parsed.number
    close_section()
    _check_numbering(kb)
    return kb


def _check_numbering(kb: ParsedKB) -> None:
    numbers = [e.number for e in kb.entries]
    seen: set[int] = set()
    for n in numbers:
        if n in seen:
            kb.problems.append(Problem(n, "duplicate entry number"))
        seen.add(n)
    if numbers:
        expected = set(range(1, max(numbers) + 1))
        for missing in sorted(expected - seen):
            kb.problems.append(Problem(missing, "entry number missing from the sequence"))
    for e in kb.entries:
        if not e.question.endswith("?"):
            kb.problems.append(Problem(e.number, "question does not end with '?'", e.question))


def parse_pdf(pdf_path: Path) -> ParsedKB:
    return parse_lines(extract_lines(pdf_path))
