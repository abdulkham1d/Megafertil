"""Run the TTS benchmark.

    uv run python -m bench.tts.run --candidate all
    uv run python -m bench.tts.run --candidate piper_ru_denis --device cpu
    uv run python -m bench.tts.run --candidate qwen3_tts_1_7b --raw   # KB text with digits/symbols

For every candidate x language it supports x answer: synthesise, save the WAV under
bench/results/tts/<candidate>/<lang>/<answer id>.wav, record time-to-first-audio and
total time in bench/results/tts/<candidate>.jsonl. The WAVs are what the three native
listeners rate (bench/tts/ratings.py).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

from bench.audio import save_wav
from bench.candidates import TTS_CANDIDATES, TTSCandidate, assert_runnable, get_tts
from bench.config import LANGS, REPO_ROOT, TTS_RESULTS_DIR, Lang
from bench.datasets import TTSAnswer, load_tts_answers
from bench.results import TTSResult, write_jsonl
from bench.tts.backends import TTSBackend, load_backend


def _display_path(path: Path) -> str:
    """Repo-relative when inside the repo (the normal case), absolute otherwise."""
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


def run_candidate(
    candidate: TTSCandidate,
    backend: TTSBackend,
    answers: Sequence[TTSAnswer],
    langs: Iterable[Lang],
    raw: bool = False,
    warmup: bool = True,
) -> list[TTSResult]:
    """Pure loop, no model loading. Skips languages the candidate does not support."""
    results: list[TTSResult] = []
    warmed = not warmup
    for lang in langs:
        if lang not in candidate.langs:
            continue
        for answer in answers:
            text = answer.text_for(lang, raw=raw)
            if not warmed:
                backend.synthesize(text, lang)
                warmed = True
            synth = backend.synthesize(text, lang)
            suffix = ".raw" if raw else ""
            wav_path = TTS_RESULTS_DIR / candidate.id / lang / f"{answer.id}{suffix}.wav"
            save_wav(wav_path, synth.samples, synth.sample_rate)
            results.append(
                TTSResult(
                    candidate=candidate.id,
                    backend=backend.name,
                    answer_id=answer.id,
                    lang=lang,
                    raw_text=raw,
                    text=text,
                    wav_path=_display_path(wav_path),
                    audio_s=synth.duration_s,
                    ttfa_ms=synth.ttfa_ms,
                    total_ms=synth.total_ms,
                )
            )
    return results


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--candidate", nargs="+", default=["all"])
    parser.add_argument("--lang", nargs="+", default=list(LANGS), choices=LANGS)
    parser.add_argument("--raw", action="store_true", help="synthesise the verbatim KB text")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--no-warmup", action="store_true")
    parser.add_argument("--allow-unverified", action="store_true")
    return parser.parse_args(argv)


def select_candidates(ids: Sequence[str]) -> list[TTSCandidate]:
    if ids == ["all"]:
        return list(TTS_CANDIDATES)
    return [get_tts(i) for i in ids]


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    answers = load_tts_answers().answers
    for candidate in select_candidates(args.candidate):
        assert_runnable(candidate, allow_unverified=args.allow_unverified)
        print(f"== {candidate.id} [{candidate.backend}] loading...", flush=True)
        backend = load_backend(candidate, device=args.device)
        results = run_candidate(
            candidate, backend, answers, args.lang, raw=args.raw, warmup=not args.no_warmup
        )
        out = TTS_RESULTS_DIR / f"{candidate.id}{'.raw' if args.raw else ''}.jsonl"
        write_jsonl(out, results)
        print(f"   {len(results)} clips -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
