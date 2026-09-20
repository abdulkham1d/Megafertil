"""Turn the owner's phone recordings into benchmark inputs.

    uv run python -m bench.prepare_recordings [--src bench/data/recordings] [--check-only]

1. Match every file in --src against the phrase ids of bench/data/phrases.yaml by
   file stem only (`ru_03.m4a` -> `ru_03`). Files that match nothing and ids without a
   file are reported, never guessed or renamed.
2. Convert each matched file to 16 kHz mono PCM-16 WAV named `<id>.wav` next to it;
   the original moves untouched into `<src>/originals/`. Needs ffmpeg (PATH, $FFMPEG,
   or the winget Gyan.FFmpeg install).
3. Run the quality check (bench/audio_quality.py) on every `<id>.wav` and print the
   report. Exit 1 if any file is unusable or any id is unmatched.

The converted files are NOT copied into bench/audio/{clean,phone}: the condition is
the owner's call (RECORDING_PROTOCOL.md).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from bench.audio import load_audio
from bench.audio_quality import Quality, analyse, format_row
from bench.config import DATA_DIR, TARGET_SAMPLE_RATE
from bench.datasets import load_phrases

DEFAULT_SRC = DATA_DIR / "recordings"
AUDIO_SUFFIXES = {".m4a", ".mp4", ".aac", ".mp3", ".wav", ".flac", ".ogg", ".opus", ".caf"}


@dataclass(frozen=True)
class Mapping:
    matched: dict[str, Path] = field(default_factory=dict)  # phrase id -> source file
    unmatched_files: tuple[Path, ...] = ()
    missing_ids: tuple[str, ...] = ()
    duplicates: tuple[Path, ...] = ()  # a second file for an id already matched

    @property
    def clean(self) -> bool:
        return not (self.unmatched_files or self.missing_ids or self.duplicates)


def map_files(src: Path, ids: list[str], skip: set[str] | None = None) -> Mapping:
    """Exact stem match, case-sensitive. `skip` are stems to ignore (converted WAVs)."""
    wanted = set(ids)
    matched: dict[str, Path] = {}
    unmatched: list[Path] = []
    duplicates: list[Path] = []
    for path in sorted(p for p in src.iterdir() if p.is_file()):
        if path.suffix.lower() not in AUDIO_SUFFIXES:
            continue
        if skip and path.name in skip:
            continue
        stem = path.stem
        if stem not in wanted:
            unmatched.append(path)
        elif stem in matched:
            duplicates.append(path)
        else:
            matched[stem] = path
    missing = tuple(i for i in ids if i not in matched)
    return Mapping(matched, tuple(unmatched), missing, tuple(duplicates))


def find_ffmpeg() -> str | None:
    env = os.environ.get("FFMPEG")
    if env and Path(env).exists():
        return env
    on_path = shutil.which("ffmpeg")
    if on_path:
        return on_path
    local = os.environ.get("LOCALAPPDATA")
    if local:
        hits = sorted(Path(local).glob("Microsoft/WinGet/Packages/Gyan.FFmpeg*/*/bin/ffmpeg.exe"))
        if hits:
            return str(hits[-1])
    return None


def convert(ffmpeg: str, src: Path, dst: Path, rate: int = TARGET_SAMPLE_RATE) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(src),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(rate),
        "-c:a",
        "pcm_s16le",
        str(dst),
    ]
    subprocess.run(cmd, check=True)


def check_wavs(src: Path, ids: list[str]) -> dict[str, Quality | str]:
    """-> id -> Quality, or the error string when the file is missing/unreadable."""
    out: dict[str, Quality | str] = {}
    for phrase_id in ids:
        path = src / f"{phrase_id}.wav"
        if not path.exists():
            out[phrase_id] = "missing"
            continue
        try:
            audio = load_audio(path)
        except Exception as exc:  # any decode failure is the verdict
            out[phrase_id] = f"cannot decode: {exc}"
            continue
        out[phrase_id] = analyse(audio.samples, audio.sample_rate)
    return out


def print_mapping(mapping: Mapping) -> None:
    print(f"matched {len(mapping.matched)} file(s) to phrase ids")
    for path in mapping.unmatched_files:
        print(f"  UNMATCHED FILE: {path.name} (no phrase id with this stem)")
    for path in mapping.duplicates:
        print(f"  DUPLICATE: {path.name} (id already has a file)")
    for phrase_id in mapping.missing_ids:
        print(f"  NO FILE FOR ID: {phrase_id}")


def print_report(results: dict[str, Quality | str]) -> int:
    unusable = listen = ok = 0
    for phrase_id, result in results.items():
        if isinstance(result, str):
            unusable += 1
            print(f"{phrase_id:<8} {result}")
            continue
        print(format_row(phrase_id, result))
        if result.verdict == "unusable":
            unusable += 1
        elif result.verdict == "listen":
            listen += 1
        else:
            ok += 1
    print(f"\n{ok} ok, {listen} to listen to, {unusable} unusable of {len(results)}")
    return unusable


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--src", type=Path, default=DEFAULT_SRC)
    parser.add_argument("--check-only", action="store_true", help="skip conversion")
    args = parser.parse_args(argv)
    src: Path = args.src
    if not src.is_dir():
        print(f"no such folder: {src}")
        return 2
    ids = [p.id for p in load_phrases().phrases]

    # 1. filenames vs ids (converted WAVs of a previous run are not "sources")
    converted = {f"{i}.wav" for i in ids}
    mapping = map_files(src, ids, skip=converted)
    print(f"== 1. files in {src} vs phrase ids")
    print_mapping(mapping)

    # 2. convert
    if not args.check_only:
        print("\n== 2. convert to 16 kHz mono PCM-16 WAV")
        ffmpeg = find_ffmpeg()
        if ffmpeg is None:
            print("ffmpeg not found (PATH, $FFMPEG or winget Gyan.FFmpeg)")
            return 2
        originals = src / "originals"
        for phrase_id, path in mapping.matched.items():
            dst = src / f"{phrase_id}.wav"
            convert(ffmpeg, path, dst)
            originals.mkdir(exist_ok=True)
            target = originals / path.name
            if path.resolve() != target.resolve():
                shutil.move(str(path), str(target))
            print(f"  {path.name} -> {dst.name}  (original -> originals/{path.name})")

    # 3. quality
    print("\n== 3. audio check")
    unusable = print_report(check_wavs(src, ids))
    return 1 if (unusable or not mapping.clean) else 0


if __name__ == "__main__":
    sys.exit(main())
