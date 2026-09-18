"""Result rows written by the STT / TTS runners and read by the report builder.

One JSONL file per candidate: bench/results/stt/<candidate>.jsonl and
bench/results/tts/<candidate>.jsonl. Rows are append-only; re-running a candidate
replaces its file.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ConfigDict

from bench.config import Condition, Lang


class STTResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate: str
    backend: str
    phrase_id: str
    lang: Lang
    condition: Condition
    mixed: bool
    reference: str
    hypothesis: str
    wer: float
    cer: float
    audio_s: float
    latency_ms: float

    @property
    def rtf(self) -> float:
        """Real-time factor: processing time / audio duration (lower is faster)."""
        return (self.latency_ms / 1000.0) / self.audio_s if self.audio_s else float("nan")


class TTSResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate: str
    backend: str
    answer_id: str
    lang: Lang
    raw_text: bool
    text: str
    wav_path: str
    audio_s: float
    ttfa_ms: float | None  # time to first audio chunk; None when the backend cannot stream
    total_ms: float

    @property
    def rtf(self) -> float:
        return (self.total_ms / 1000.0) / self.audio_s if self.audio_s else float("nan")


R = TypeVar("R", STTResult, TTSResult)


def write_jsonl(path: Path, rows: Iterable[BaseModel]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(row.model_dump_json() + "\n")


def read_jsonl(path: Path, model: type[R]) -> list[R]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return [model.model_validate_json(line) for line in fh if line.strip()]


def read_all(directory: Path, model: type[R]) -> list[R]:
    rows: list[R] = []
    for path in sorted(directory.glob("*.jsonl")):
        rows.extend(read_jsonl(path, model))
    return rows
