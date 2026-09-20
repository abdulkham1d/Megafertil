"""Inventory of recordings: which phrases have audio per condition, durations, sample
rates, and the quality line of bench/audio_quality.py (levels, clipping, edge silence,
noise floor, verdict).

    uv run python -m bench.check_audio

Exit code 1 if any present file cannot be decoded or is unusable. Missing files are
listed, not fatal: the STT runner skips them. Phone recordings are converted and
checked first with `python -m bench.prepare_recordings` (RECORDING_PROTOCOL.md).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

import soundfile as sf

from bench.audio import load_audio
from bench.audio_quality import Quality, analyse, format_row
from bench.config import CONDITIONS, Condition, audio_path
from bench.datasets import load_phrases


@dataclass(frozen=True)
class AudioInfo:
    condition: Condition
    phrase_id: str
    duration_s: float | None
    sample_rate: int | None
    channels: int | None
    error: str | None = None
    quality: Quality | None = None

    @property
    def present(self) -> bool:
        return self.error != "missing"


def inspect_all() -> list[AudioInfo]:
    infos: list[AudioInfo] = []
    for condition in CONDITIONS:
        for phrase in load_phrases().phrases:
            path = audio_path(condition, phrase.id)
            if not path.exists():
                infos.append(AudioInfo(condition, phrase.id, None, None, None, "missing"))
                continue
            try:
                meta = sf.info(str(path))
                audio = load_audio(path)
                infos.append(
                    AudioInfo(
                        condition,
                        phrase.id,
                        meta.duration,
                        meta.samplerate,
                        meta.channels,
                        quality=analyse(audio.samples, audio.sample_rate),
                    )
                )
            except (RuntimeError, sf.LibsndfileError) as exc:  # unreadable file
                infos.append(AudioInfo(condition, phrase.id, None, None, None, str(exc)))
    return infos


def main() -> int:
    infos = inspect_all()
    broken = 0
    for condition in CONDITIONS:
        rows = [i for i in infos if i.condition == condition]
        present = [i for i in rows if i.present]
        print(f"[{condition}] {len(present)}/{len(rows)} recordings")
        for i in rows:
            if i.error == "missing":
                continue
            if i.error:
                broken += 1
                print(f"   {i.phrase_id}: CANNOT DECODE: {i.error}")
            else:
                print(
                    f"   {i.sample_rate} Hz {i.channels} ch  {format_row(i.phrase_id, i.quality)}"
                )
                if i.quality is not None and not i.quality.usable:
                    broken += 1
        missing = [i.phrase_id for i in rows if i.error == "missing"]
        if missing:
            print(f"   missing: {', '.join(missing)}")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
