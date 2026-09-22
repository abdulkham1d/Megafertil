"""Parse the client's Uzbek translation of the KB (`Mega_Fertil_624_savol_javob_UZ.pdf`).

Document shape (a different export than the Russian PDF, see parse.py):

    MEGA FERTIL / 624 ta savol va javob / ... / Mundarija        <- title page
    1.  Xizmat, konsultatsiya va shifokorga yo‘naltirish (120 ta savol)   <- TOC line
    ...
     Xizmat, konsultatsiya va shifokorga yo‘naltirish            <- section header (= TOC title)
     1. Konsultatsiyalarni kim o‘tkazadi?                        <- question, may wrap
        — Nutritsiologiya, ... bo‘yicha sertifikatlangan         <- answer, wraps over lines
        mutaxassislar.
    Mega Fertil — savol-javoblar to‘plami                    2   <- page footer, ignored
    Jami takrorlarsiz: 624 ta savol va javob (...)               <- trailer, stop

The TOC gives the section titles and the expected entry count per section; the body is
read only from the first section header on, so the TOC's own "N." lines are never
mistaken for entries. The text is kept verbatim (whitespace collapsed): the client's
apostrophes (‘ U+2018 for oʻ/gʻ, ’ U+2019 as tutuq belgisi) are not normalised.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from kb.ingest.parse import WS_RE, Problem, Section, extract_lines

TOC_RE = re.compile(r"^(\d{1,2})\.\s+(.+?)\s+\((\d+)\s+ta\s+savol\)$")
ENTRY_RE = re.compile(r"^(\d{1,3})\.\s+(.+)$")
ANSWER_RE = re.compile(r"^—\s*(.*)$")
FOOTER_RE = re.compile(r"^Mega Fertil — savol-javoblar to.plami")
TRAILER_RE = re.compile(r"^Jami takrorlarsiz")


@dataclass(frozen=True)
class ParsedUzEntry:
    number: int
    section: str
    question: str
    answer: str


@dataclass(frozen=True)
class TocSection:
    title: str
    count: int


@dataclass
class ParsedUzKB:
    toc: list[TocSection] = field(default_factory=list)
    entries: list[ParsedUzEntry] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)

    @property
    def by_number(self) -> dict[int, ParsedUzEntry]:
        return {e.number: e for e in self.entries}


@dataclass
class _Draft:
    number: int
    section: str
    question: list[str]
    answer: list[str] | None = None  # None until the "—" line is seen


def _join(parts: list[str]) -> str:
    return WS_RE.sub(" ", " ".join(parts)).strip()


def _close(draft: _Draft | None, kb: ParsedUzKB) -> None:
    if draft is None:
        return
    question = _join(draft.question)
    answer = _join(draft.answer or [])
    if not question:
        kb.problems.append(Problem(draft.number, "empty question"))
        return
    if not answer:
        kb.problems.append(Problem(draft.number, "no '—' answer line", question[:120]))
        return
    if not question.endswith("?"):
        kb.problems.append(Problem(draft.number, "question does not end with '?'", question))
    kb.entries.append(ParsedUzEntry(draft.number, draft.section, question, answer))


def parse_lines(lines: list[str]) -> ParsedUzKB:
    kb = ParsedUzKB()
    titles: set[str] = set()
    section = ""
    draft: _Draft | None = None
    section_first: int | None = None
    section_last: int | None = None
    last_number = 0
    in_body = False

    def close_section() -> None:
        if section and section_first is not None and section_last is not None:
            kb.sections.append(Section(section, section_first, section_last))

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if not in_body:
            toc = TOC_RE.match(line)
            if toc:
                kb.toc.append(TocSection(toc.group(2).strip(), int(toc.group(3))))
                titles.add(toc.group(2).strip())
                continue
            if line in titles:
                in_body = True  # the first section header ends the title page
            else:
                continue
        if TRAILER_RE.match(line):
            break
        if FOOTER_RE.match(line):
            continue
        if line in titles:
            _close(draft, kb)
            draft = None
            close_section()
            section, section_first, section_last = line, None, None
            continue
        entry = ENTRY_RE.match(line)
        expected = last_number + 1
        # A numbered line is a new entry only when it continues the sequence; "2. ..." inside
        # an answer (a list) is text. A jump forward is accepted and reported as a gap.
        if entry and int(entry.group(1)) >= expected:
            _close(draft, kb)
            number = int(entry.group(1))
            if number > expected:
                for missing in range(expected, number):
                    kb.problems.append(Problem(missing, "entry number missing from the sequence"))
            draft = _Draft(number, section, [entry.group(2)])
            last_number = number
            section_first = number if section_first is None else section_first
            section_last = number
            continue
        if draft is None:
            kb.problems.append(Problem(None, "text outside entries", line[:120]))
            continue
        answer = ANSWER_RE.match(line)
        if answer and draft.answer is None:
            draft.answer = [answer.group(1)]
        elif draft.answer is None:
            draft.question.append(line)
        else:
            draft.answer.append(line)
    _close(draft, kb)
    close_section()
    _check_counts(kb)
    return kb


def _check_counts(kb: ParsedUzKB) -> None:
    if not kb.toc:
        kb.problems.append(Problem(None, "no table of contents found"))
    for toc, found in zip(kb.toc, kb.sections, strict=False):
        n = found.last_number - found.first_number + 1
        if toc.title != found.title or toc.count != n:
            message = f"section '{found.title}' has {n} entries, TOC says {toc.count}"
            kb.problems.append(Problem(found.first_number, message))
    if len(kb.toc) != len(kb.sections):
        message = f"{len(kb.toc)} sections in the TOC, {len(kb.sections)} in the body"
        kb.problems.append(Problem(None, message))


def parse_pdf(pdf_path: Path) -> ParsedUzKB:
    return parse_lines(extract_lines(pdf_path))
