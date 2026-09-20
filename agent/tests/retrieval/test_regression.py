"""Retrieval regression set (agent/tests/retrieval/regression.yaml).

`test_regression_set_is_well_formed` always runs (no stack needed) and keeps the set
honest: enough cases, every section and every needs_review topic covered, no KB question
copied verbatim, every expected number real.

`test_live_retrieval_regression` is opt-in — it needs the compose stack with embeddings:

    KB_REGRESSION=1 CRM_URL=http://localhost:8010 CRM_TOKEN=<token> \\
        uv run pytest agent/tests/retrieval -s -m regression

It prints top-1 accuracy, the score-band distribution and the misses, and fails when
accuracy drops below `min_top1_accuracy`, an out-of-KB question escapes the escalate
band, or a needs_review entry is returned by production search. The baseline numbers
are recorded in docs/DECISIONS.md.
"""

from __future__ import annotations

import json
import logging
import os
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml

from agent.config import ENTRIES_JSON, AgentConfig
from agent.kb import KBHit

SET_PATH = Path(__file__).parent / "regression.yaml"
NEEDS_REVIEW = {65, 112, 193, 233, 348, 381, 399}  # CLAUDE.md section 9
MIN_IN_KB_CASES = 80
OUT_OF_KB_CASES = 10


@dataclass(frozen=True)
class Case:
    query: str
    expect: tuple[int, ...]  # empty = out of the KB
    needs_review: bool

    @property
    def in_kb(self) -> bool:
        return bool(self.expect)


@dataclass(frozen=True)
class Floors:
    min_top1_accuracy: float
    max_false_answers: int
    min_out_of_kb_below_cos_lo: int


def load_cases() -> tuple[Floors, list[Case]]:
    data = yaml.safe_load(SET_PATH.read_text(encoding="utf-8"))
    cases = []
    for raw in data["cases"]:
        expect = raw.get("expect")
        numbers = () if expect is None else tuple(expect) if isinstance(expect, list) else (expect,)
        cases.append(Case(raw["q"].strip(), numbers, bool(raw.get("needs_review"))))
    floors = Floors(
        float(data["min_top1_accuracy"]),
        int(data["max_false_answers"]),
        int(data["min_out_of_kb_below_cos_lo"]),
    )
    return floors, cases


def entries_by_number() -> dict[int, dict]:
    return {e["number"]: e for e in json.loads(ENTRIES_JSON.read_text(encoding="utf-8"))}


# ------------------------------------------------------------------ always on
def test_regression_set_is_well_formed():
    floors, cases = load_cases()
    entries = entries_by_number()
    in_kb = [c for c in cases if c.in_kb]
    out = [c for c in cases if not c.in_kb]
    assert len(in_kb) >= MIN_IN_KB_CASES and len(out) == OUT_OF_KB_CASES
    assert 0.0 <= floors.min_top1_accuracy <= 1.0
    assert 0 <= floors.max_false_answers <= len(in_kb)
    assert 0 <= floors.min_out_of_kb_below_cos_lo <= OUT_OF_KB_CASES
    assert len({c.query for c in cases}) == len(cases), "duplicate queries"

    sections = {e["section"] for e in entries.values()}
    covered = {entries[c.expect[0]]["section"] for c in in_kb}
    assert covered == sections, f"sections without a case: {sections - covered}"

    review_covered = {n for c in in_kb if c.needs_review for n in c.expect} & NEEDS_REVIEW
    assert review_covered == NEEDS_REVIEW, (
        f"needs_review topics missing: {NEEDS_REVIEW - review_covered}"
    )

    for c in in_kb:
        for n in c.expect:
            assert n in entries, f"unknown KB number {n} for {c.query!r}"
            assert c.query.lower() != entries[n]["question_ru"].strip().lower(), (
                f"case copies KB question Q{n}"
            )
        flagged = {n for n in c.expect if entries[n]["needs_review"]}
        assert c.needs_review == (c.expect[0] in flagged), (
            f"{c.query!r}: needs_review flag disagrees with entries.json for Q{c.expect[0]}"
        )


# ------------------------------------------------------------------ opt-in, live CRM
def band(score: float, th) -> str:
    if score >= th.answer:
        return "answer"
    if score >= th.clarify:
        return "clarify"
    return "escalate"


def fmt(hits: list[KBHit]) -> str:
    return ", ".join(f"Q{h.number}={h.score:.2f}" for h in hits) or "-"


@pytest.mark.regression
def test_live_retrieval_regression():
    if os.environ.get("KB_REGRESSION") != "1":
        pytest.skip("opt-in: set KB_REGRESSION=1 with CRM_URL / CRM_TOKEN and the stack up")
    from agent.kb import HttpKB

    logging.getLogger("httpx").setLevel(logging.WARNING)  # one request per case, keep quiet
    config = AgentConfig(lang="ru")
    th = config.retrieval
    cos_lo = float(os.environ.get("KB_RETRIEVAL_COS_LO", "0.86"))
    kb = HttpKB(config.endpoints.crm_url, config.endpoints.crm_token)
    assert kb.has_language("ru"), (
        "the CRM has no speakable Russian entries (run ingest_kb/embed_kb)"
    )
    floors, cases = load_cases()

    hits_top1 = 0
    hits_top3 = 0
    approved: list[Case] = []
    bands_all: Counter[str] = Counter()
    bands_correct: Counter[str] = Counter()
    misses: list[str] = []
    review_lines: list[str] = []
    review_ready = 0
    out_lines: list[str] = []
    out_bands: Counter[str] = Counter()
    out_below_cos_lo = 0
    leaked: list[str] = []

    for c in cases:
        hits = kb.search(c.query, "ru", th.top_k)
        top = hits[0] if hits else None
        top_score = top.score if top else 0.0
        if not c.in_kb:
            b = band(top_score, th)
            out_bands[b] += 1
            cosine = top.cosine if top and top.cosine is not None else 0.0
            if cosine < cos_lo:
                out_below_cos_lo += 1
            out_lines.append(f"  [{b:8}] cos={cosine:.3f} {c.query!r} -> {fmt(hits)}")
            continue
        if c.needs_review:
            returned = {h.number for h in hits} & NEEDS_REVIEW
            if returned:
                leaked.append(f"{c.query!r} returned needs_review {sorted(returned)}")
            diag = kb.search(c.query, "ru", th.top_k, include_review=True)
            ready = bool(diag) and diag[0].number in c.expect
            review_ready += ready
            review_lines.append(
                f"  [{'ready' if ready else 'MISS '}] {c.query!r}: production {band(top_score, th)} "
                f"{fmt(hits)} | with review {fmt(diag)}"
            )
            continue
        approved.append(c)
        b = band(top_score, th)
        bands_all[b] += 1
        if top and top.number in c.expect:
            hits_top1 += 1
            bands_correct[b] += 1
        else:
            misses.append(
                f"  expected Q{'/'.join(map(str, c.expect))} [{b}] {c.query!r} -> {fmt(hits)}"
            )
        if any(h.number in c.expect for h in hits):
            hits_top3 += 1

    n = len(approved)
    acc = hits_top1 / n
    false_answers = bands_all["answer"] - bands_correct["answer"]
    lines = [
        "",
        "=== retrieval regression (live CRM) ===",
        f"in-KB approved cases: {n}   top-1 accuracy: {acc:.1%} ({hits_top1}/{n})   "
        f"top-3 recall: {hits_top3 / n:.1%}",
        f"top-1 band distribution (all): answer {bands_all['answer']}, clarify {bands_all['clarify']}, "
        f"escalate {bands_all['escalate']}",
        f"top-1 band distribution (correct only): answer {bands_correct['answer']}, "
        f"clarify {bands_correct['clarify']}, escalate {bands_correct['escalate']}",
        f"false answers (wrong top-1 in the answer band, would be spoken): {false_answers}",
        f"misses ({len(misses)}):",
        *misses,
        f"needs_review topics ({len(review_lines)}), ready once approved: {review_ready}/{len(review_lines)}:",
        *review_lines,
        f"out-of-KB ({len(out_lines)}): bands answer {out_bands['answer']}, clarify {out_bands['clarify']}, "
        f"escalate {out_bands['escalate']}; cosine below COS_LO={cos_lo}: {out_below_cos_lo}/{len(out_lines)}",
        *out_lines,
    ]
    print("\n".join(lines))

    assert not leaked, "needs_review entries returned by production search:\n" + "\n".join(leaked)
    assert out_bands["answer"] == 0 and out_bands["clarify"] == 0, (
        "out-of-KB question did not land in the escalate band"
    )
    assert out_below_cos_lo >= floors.min_out_of_kb_below_cos_lo, (
        f"only {out_below_cos_lo} out-of-KB cases below COS_LO (baseline "
        f"{floors.min_out_of_kb_below_cos_lo})"
    )
    assert false_answers <= floors.max_false_answers, (
        f"{false_answers} wrong answers in the answer band (baseline {floors.max_false_answers})"
    )
    assert acc >= floors.min_top1_accuracy, (
        f"top-1 accuracy {acc:.1%} below the recorded baseline {floors.min_top1_accuracy:.1%}"
    )
