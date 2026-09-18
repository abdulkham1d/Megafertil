"""Run the STT benchmark.

    uv run python -m bench.stt.run --candidate all --condition clean phone
    uv run python -m bench.stt.run --candidate rubaistt_v2_medium --backend faster_whisper

For every candidate x condition x phrase with a recording at
bench/audio/<condition>/<phrase id>.wav: transcribe, time the call, score WER/CER
against the reference, append a row to bench/results/stt/<candidate>.jsonl.
Latency here is file-level (whole utterance in, text out); streaming partial
latency is a Phase 2 measurement.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Iterable, Sequence

from bench.audio import Audio, load_audio
from bench.candidates import STT_CANDIDATES, STTCandidate, assert_runnable, get_stt
from bench.config import CONDITIONS, STT_RESULTS_DIR, Condition, audio_path
from bench.datasets import Phrase, load_phrases
from bench.metrics import score
from bench.results import STTResult, write_jsonl
from bench.stt.backends import STTBackend, load_backend


def transcribe_timed(backend: STTBackend, audio: Audio, lang: str) -> tuple[str, float]:
    t0 = time.perf_counter()
    text = backend.transcribe(audio, lang)  # type: ignore[arg-type]
    return text, (time.perf_counter() - t0) * 1000.0


def run_candidate(
    candidate: STTCandidate,
    backend: STTBackend,
    phrases: Sequence[Phrase],
    conditions: Iterable[Condition],
    warmup: bool = True,
) -> tuple[list[STTResult], list[str]]:
    """Pure loop, no model loading: returns (results, ids of phrases with no recording)."""
    results: list[STTResult] = []
    missing: list[str] = []
    warmed = not warmup
    for condition in conditions:
        for phrase in phrases:
            path = audio_path(condition, phrase.id)
            if not path.exists():
                missing.append(f"{condition}/{phrase.id}")
                continue
            audio = load_audio(path)
            if not warmed:
                backend.transcribe(audio, phrase.lang)  # first call pays kernel/cache costs
                warmed = True
            hypothesis, latency_ms = transcribe_timed(backend, audio, phrase.lang)
            s = score(phrase.text, hypothesis, phrase.lang)
            results.append(
                STTResult(
                    candidate=candidate.id,
                    backend=backend.name,
                    phrase_id=phrase.id,
                    lang=phrase.lang,
                    condition=condition,
                    mixed=phrase.mixed,
                    reference=phrase.text,
                    hypothesis=hypothesis,
                    wer=s.wer,
                    cer=s.cer,
                    audio_s=audio.duration_s,
                    latency_ms=latency_ms,
                )
            )
    return results, missing


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--candidate", nargs="+", default=["all"], help="candidate ids or 'all'")
    parser.add_argument("--condition", nargs="+", default=list(CONDITIONS), choices=CONDITIONS)
    parser.add_argument("--backend", default=None, help="override the candidate's default backend")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--compute-type", default="float16")
    parser.add_argument("--no-warmup", action="store_true")
    parser.add_argument("--allow-unverified", action="store_true")
    return parser.parse_args(argv)


def select_candidates(ids: Sequence[str]) -> list[STTCandidate]:
    if ids == ["all"]:
        return list(STT_CANDIDATES)
    return [get_stt(i) for i in ids]


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    phrases = load_phrases().phrases
    for candidate in select_candidates(args.candidate):
        assert_runnable(candidate, allow_unverified=args.allow_unverified)
        backend_name = args.backend or candidate.default_backend
        print(f"== {candidate.id} [{backend_name}] loading...", flush=True)
        backend = load_backend(
            backend_name, candidate, device=args.device, compute_type=args.compute_type
        )
        results, missing = run_candidate(
            candidate, backend, phrases, args.condition, warmup=not args.no_warmup
        )
        out = STT_RESULTS_DIR / f"{candidate.id}.jsonl"
        write_jsonl(out, results)
        print(f"   {len(results)} utterances -> {out}")
        if missing:
            shown = ", ".join(missing[:6]) + (" ..." if len(missing) > 6 else "")
            print(f"   skipped {len(missing)} with no recording: {shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
