"""Aggregate native-listener ratings for the TTS clips.

Listeners fill bench/results/tts_ratings.csv (copy bench/data/ratings_template.csv):

    listener,candidate,lang,answer_id,score,comment
    L1,navoiy,uz,kb_003,4,"raqamlar to'g'ri, ohang biroz tez"

score is 1 (unusable) .. 5 (sounds like a person). Three listeners per language is the
Phase 0 requirement; the summary flags candidates with fewer.

    uv run python -m bench.tts.ratings
"""

from __future__ import annotations

import csv
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from bench.config import RATINGS_PATH, Lang

REQUIRED_LISTENERS = 3
_COLUMNS = ("listener", "candidate", "lang", "answer_id", "score", "comment")


@dataclass(frozen=True)
class Rating:
    listener: str
    candidate: str
    lang: Lang
    answer_id: str
    score: int
    comment: str


@dataclass(frozen=True)
class RatingSummary:
    candidate: str
    lang: Lang
    mean: float
    stdev: float
    n_ratings: int
    n_listeners: int

    @property
    def complete(self) -> bool:
        return self.n_listeners >= REQUIRED_LISTENERS


def parse_rows(rows: list[dict[str, str]]) -> list[Rating]:
    ratings: list[Rating] = []
    for i, row in enumerate(rows, start=2):
        missing = [c for c in _COLUMNS[:-1] if not (row.get(c) or "").strip()]
        if missing:
            raise ValueError(f"ratings row {i}: missing {missing}")
        lang = row["lang"].strip()
        if lang not in ("uz", "ru"):
            raise ValueError(f"ratings row {i}: lang must be uz or ru, got {lang!r}")
        try:
            score = int(row["score"])
        except ValueError as exc:
            raise ValueError(f"ratings row {i}: score must be an integer 1-5") from exc
        if not 1 <= score <= 5:
            raise ValueError(f"ratings row {i}: score must be 1-5, got {score}")
        ratings.append(
            Rating(
                listener=row["listener"].strip(),
                candidate=row["candidate"].strip(),
                lang=lang,  # type: ignore[arg-type]
                answer_id=row["answer_id"].strip(),
                score=score,
                comment=(row.get("comment") or "").strip(),
            )
        )
    return ratings


def load_ratings(path: Path = RATINGS_PATH) -> list[Rating]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None or [c.strip() for c in reader.fieldnames] != list(_COLUMNS):
            raise ValueError(f"{path}: header must be {','.join(_COLUMNS)}")
        return parse_rows(list(reader))


def summarise(ratings: list[Rating]) -> list[RatingSummary]:
    groups: dict[tuple[str, str], list[Rating]] = defaultdict(list)
    for r in ratings:
        groups[(r.candidate, r.lang)].append(r)
    out: list[RatingSummary] = []
    for (candidate, lang), rs in sorted(groups.items()):
        scores = [r.score for r in rs]
        out.append(
            RatingSummary(
                candidate=candidate,
                lang=lang,  # type: ignore[arg-type]
                mean=statistics.fmean(scores),
                stdev=statistics.pstdev(scores) if len(scores) > 1 else 0.0,
                n_ratings=len(scores),
                n_listeners=len({r.listener for r in rs}),
            )
        )
    return out


def main() -> int:
    summaries = summarise(load_ratings())
    if not summaries:
        print(f"no ratings yet at {RATINGS_PATH}")
        return 0
    print(f"{'candidate':28s} {'lang':4s} {'mean':>5s} {'sd':>5s} {'n':>3s} {'listeners':>9s}")
    for s in summaries:
        flag = "" if s.complete else f"  (need {REQUIRED_LISTENERS})"
        stats = f"{s.mean:5.2f} {s.stdev:5.2f} {s.n_ratings:3d} {s.n_listeners:9d}"
        print(f"{s.candidate:28s} {s.lang:4s} {stats}{flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
