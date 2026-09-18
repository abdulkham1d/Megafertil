"""Build the tables in bench/REPORT.md from bench/results/.

    uv run python -m bench.report

Generated blocks sit between `<!-- BEGIN GENERATED:<name> -->` / `<!-- END GENERATED:<name> -->`
markers; everything outside them (the per-layer recommendations) is hand-written and
preserved. Numbers: corpus WER/CER (total edits over total reference words/chars),
latency median and p95, real-time factor (processing time / audio duration).
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from bench.config import REPORT_PATH, STT_RESULTS_DIR, TTS_RESULTS_DIR
from bench.metrics import corpus_cer, corpus_wer
from bench.results import STTResult, TTSResult, read_all
from bench.tts.ratings import RatingSummary, load_ratings, summarise

SECTIONS = ("stt", "stt_worst", "tts")


def _fmt(value: float | None, digits: int = 1, suffix: str = "") -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "—"
    return f"{value:.{digits}f}{suffix}"


def _median(values: Sequence[float]) -> float:
    return float(np.median(values)) if values else float("nan")


def _p95(values: Sequence[float]) -> float:
    return float(np.percentile(values, 95)) if values else float("nan")


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    if not rows:
        return (
            "_No results yet. Run the benchmark (bench/README.md) and re-run "
            "`python -m bench.report`._\n"
        )
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines.extend("| " + " | ".join(r) + " |" for r in rows)
    return "\n".join(lines) + "\n"


def stt_table(results: Sequence[STTResult]) -> str:
    groups: dict[tuple[str, str, str, str], list[STTResult]] = defaultdict(list)
    for r in results:
        groups[(r.candidate, r.backend, r.lang, r.condition)].append(r)
        if r.mixed:
            groups[(r.candidate, r.backend, "uz-mixed", r.condition)].append(r)
    rows = []
    for (candidate, backend, lang, condition), rs in sorted(groups.items()):
        score_lang = "uz" if lang.startswith("uz") else "ru"
        pairs = [(r.reference, r.hypothesis) for r in rs]
        lat = [r.latency_ms for r in rs]
        rtf = [r.rtf for r in rs]
        rows.append(
            [
                candidate,
                backend,
                lang,
                condition,
                str(len(rs)),
                _fmt(100 * corpus_wer(pairs, score_lang), 1, "%"),
                _fmt(100 * corpus_cer(pairs, score_lang), 1, "%"),
                _fmt(_median(lat), 0),
                _fmt(_p95(lat), 0),
                _fmt(_median(rtf), 2),
            ]
        )
    return _table(
        [
            "candidate",
            "backend",
            "lang",
            "condition",
            "n",
            "WER",
            "CER",
            "latency p50 ms",
            "latency p95 ms",
            "RTF p50",
        ],
        rows,
    )


def stt_worst_table(results: Sequence[STTResult], per_candidate: int = 3) -> str:
    by_candidate: dict[str, list[STTResult]] = defaultdict(list)
    for r in results:
        by_candidate[r.candidate].append(r)
    rows = []
    for candidate, rs in sorted(by_candidate.items()):
        for r in sorted(rs, key=lambda x: x.wer, reverse=True)[:per_candidate]:
            rows.append(
                [
                    candidate,
                    f"{r.condition}/{r.phrase_id}",
                    _fmt(100 * r.wer, 0, "%"),
                    r.reference,
                    r.hypothesis or "_(empty)_",
                ]
            )
    return _table(["candidate", "utterance", "WER", "reference", "hypothesis"], rows)


def tts_table(results: Sequence[TTSResult], ratings: Sequence[RatingSummary]) -> str:
    rating_by_key = {(s.candidate, s.lang): s for s in ratings}
    groups: dict[tuple[str, str, bool], list[TTSResult]] = defaultdict(list)
    for r in results:
        groups[(r.candidate, r.lang, r.raw_text)].append(r)
    rows = []
    for (candidate, lang, raw), rs in sorted(groups.items()):
        ttfa = [r.ttfa_ms for r in rs if r.ttfa_ms is not None]
        total = [r.total_ms for r in rs]
        rtf = [r.rtf for r in rs]
        rating = rating_by_key.get((candidate, lang))
        rating_cell = "—"
        if rating:
            plural = "s" if rating.n_listeners != 1 else ""
            flag = "" if rating.complete else f" (only {rating.n_listeners} listener{plural})"
            rating_cell = f"{rating.mean:.2f} ± {rating.stdev:.2f}{flag}"
        rows.append(
            [
                candidate,
                lang,
                "raw KB text" if raw else "spoken form",
                str(len(rs)),
                _fmt(_median(ttfa), 0) if ttfa else "n/a (blocking)",
                _fmt(_p95(ttfa), 0) if ttfa else "—",
                _fmt(_median(total), 0),
                _fmt(_median(rtf), 2),
                rating_cell,
            ]
        )
    return _table(
        [
            "candidate",
            "lang",
            "text",
            "n",
            "TTFA p50 ms",
            "TTFA p95 ms",
            "total p50 ms",
            "RTF p50",
            "listener score (1-5)",
        ],
        rows,
    )


def splice(document: str, section: str, content: str) -> str:
    begin = f"<!-- BEGIN GENERATED:{section} -->"
    end = f"<!-- END GENERATED:{section} -->"
    pattern = re.compile(re.escape(begin) + r".*?" + re.escape(end), flags=re.DOTALL)
    if not pattern.search(document):
        raise ValueError(f"REPORT.md is missing the markers for section {section!r}")
    return pattern.sub(lambda _m: f"{begin}\n{content}{end}", document, count=1)


def build_sections() -> dict[str, str]:
    stt = read_all(STT_RESULTS_DIR, STTResult)
    tts = read_all(TTS_RESULTS_DIR, TTSResult)
    ratings = summarise(load_ratings())
    return {
        "stt": stt_table(stt),
        "stt_worst": stt_worst_table(stt),
        "tts": tts_table(tts, ratings),
    }


def render(report_path: Path = REPORT_PATH) -> str:
    document = report_path.read_text(encoding="utf-8")
    for name, content in build_sections().items():
        document = splice(document, name, content)
    return document


def main() -> int:
    REPORT_PATH.write_text(render(), encoding="utf-8")
    print(f"updated {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
