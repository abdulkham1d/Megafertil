"""Quality checks for one recording: levels, clipping, leading/trailing silence, and
the verdict "usable for the benchmark or not". Pure numpy, no file I/O, so it is
unit-tested on synthetic signals and shared by prepare_recordings and check_audio.

Three verdict levels:
  problems  unusable for the benchmark (silent, clipped, far too quiet, wrong length)
  checks    a person must listen before use — the numbers cannot decide (speech starts
            within 100 ms of the file start: the first consonant may be truncated;
            same at the end)
  warnings  worth knowing, still usable (low level, noisy floor, long silence, DC)

Thresholds for caller-style speech at 16 kHz mono:
  peak  < -20 dBFS      too quiet (the STT front-ends normalise, but the noise floor
                        rises with the gain)
  RMS   < -35 dBFS      low level
  clipping              >= CLIP_RUN consecutive samples at full scale
  noise floor           10th percentile of the 20 ms frame levels; silence is anything
                        below max(-45 dBFS, floor + 10 dB); SNR < 10 dB is unusable,
                        < 20 dB is a warning
  silence at the edges  < 0.10 s -> check; > 3 s wastes the latency measurement
                        (the protocol asks for ~0.3 s)
  duration              < 0.8 s or > 25 s cannot be a phrase from the set
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

SILENCE_DBFS = -45.0  # frame RMS below this is silence (raised on noisy files)
FLOOR_MARGIN_DB = 10.0
ONSET_FRAMES = 3  # consecutive loud frames (60 ms) that count as speech, not a click
MIN_SNR_DB = 10.0
WARN_SNR_DB = 20.0
FRAME_S = 0.02
CLIP_LEVEL = 0.999
CLIP_RUN = 3  # consecutive full-scale samples that count as a clipped run
MIN_PEAK_DBFS = -20.0
MIN_RMS_DBFS = -35.0
MIN_EDGE_SILENCE_S = 0.10
MAX_EDGE_SILENCE_S = 3.0
MIN_DURATION_S = 0.8
MAX_DURATION_S = 25.0


def dbfs(value: float) -> float:
    return float(20 * np.log10(value)) if value > 0 else float("-inf")


@dataclass(frozen=True)
class Quality:
    duration_s: float
    peak_dbfs: float
    rms_dbfs: float
    dc_offset: float
    clipped_samples: int
    clipped_runs: int
    leading_silence_s: float
    trailing_silence_s: float
    noise_floor_dbfs: float
    snr_db: float
    problems: tuple[str, ...] = field(default_factory=tuple)  # unusable for the benchmark
    checks: tuple[str, ...] = field(default_factory=tuple)  # listen before use
    warnings: tuple[str, ...] = field(default_factory=tuple)  # worth a look, still usable

    @property
    def usable(self) -> bool:
        return not self.problems

    @property
    def verdict(self) -> str:
        if self.problems:
            return "unusable"
        return "listen" if self.checks else "ok"


def _frame_rms(samples: np.ndarray, frame: int) -> np.ndarray:
    n = len(samples) // frame
    if n == 0:
        return np.array([float(np.sqrt(np.mean(samples**2)))]) if len(samples) else np.array([])
    frames = samples[: n * frame].reshape(n, frame)
    return np.sqrt(np.mean(frames**2, axis=1))


def _onset(loud: np.ndarray) -> int | None:
    """Index of the first frame that starts ONSET_FRAMES consecutive loud frames."""
    run = 0
    for i, flag in enumerate(loud):
        run = run + 1 if flag else 0
        if run >= ONSET_FRAMES:
            return i - ONSET_FRAMES + 1
    return None


def _edges_and_snr(samples: np.ndarray, rate: int) -> tuple[float, float, float, float]:
    """-> (leading silence s, trailing silence s, noise floor dBFS, SNR dB)."""
    frame = max(1, int(rate * FRAME_S))
    rms = _frame_rms(samples, frame)
    total = len(samples) / rate
    if len(rms) == 0:
        return 0.0, 0.0, float("-inf"), 0.0
    floor = float(np.percentile(rms, 10))
    threshold = max(10 ** (SILENCE_DBFS / 20), floor * 10 ** (FLOOR_MARGIN_DB / 20))
    loud = rms > threshold
    if not loud.any():
        # a file with no silence at all: the percentile is speech, not the floor
        floor = float(rms.min())
        loud = rms > 10 ** (SILENCE_DBFS / 20)
    first = _onset(loud)
    if first is None:
        return total, total, dbfs(floor), 0.0
    last_rev = _onset(loud[::-1])
    last = len(loud) - 1 - (last_rev if last_rev is not None else 0)
    leading = first * frame / rate
    trailing = max(0.0, (len(samples) - (last + 1) * frame) / rate)
    speech = float(np.sqrt(np.mean(rms[loud] ** 2)))
    snr = dbfs(speech) - dbfs(floor) if floor > 0 else 99.0
    return leading, trailing, dbfs(floor), snr


def _clipping(samples: np.ndarray) -> tuple[int, int]:
    hot = np.abs(samples) >= CLIP_LEVEL
    clipped = int(hot.sum())
    if clipped == 0:
        return 0, 0
    # count runs of >= CLIP_RUN consecutive full-scale samples
    padded = np.concatenate(([False], hot, [False]))
    edges = np.flatnonzero(np.diff(padded.astype(np.int8)))
    starts, ends = edges[0::2], edges[1::2]
    runs = int(((ends - starts) >= CLIP_RUN).sum())
    return clipped, runs


def analyse(samples: np.ndarray, rate: int) -> Quality:
    """`samples` float32 mono in [-1, 1]."""
    x = np.asarray(samples, dtype=np.float32)
    duration = len(x) / rate if rate else 0.0
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    rms = float(np.sqrt(np.mean(x**2))) if len(x) else 0.0
    dc = float(np.mean(x)) if len(x) else 0.0
    clipped, runs = _clipping(x)
    lead, trail, floor, snr = _edges_and_snr(x, rate)

    problems: list[str] = []
    checks: list[str] = []
    warnings: list[str] = []
    if duration < MIN_DURATION_S:
        problems.append(f"too short ({duration:.2f} s)")
    if duration > MAX_DURATION_S:
        problems.append(f"too long ({duration:.1f} s)")
    if peak == 0.0 or lead >= duration:
        problems.append("silent file")
    else:
        if dbfs(peak) < MIN_PEAK_DBFS:
            problems.append(f"too quiet (peak {dbfs(peak):.1f} dBFS)")
        elif dbfs(rms) < MIN_RMS_DBFS:
            warnings.append(f"low level (RMS {dbfs(rms):.1f} dBFS)")
        if runs > 0:
            problems.append(f"clipping ({runs} runs, {clipped} samples at full scale)")
        elif clipped > 0:
            warnings.append(f"{clipped} samples at full scale (no run >= {CLIP_RUN})")
        if snr < MIN_SNR_DB:
            problems.append(f"noise (SNR {snr:.0f} dB, floor {floor:.0f} dBFS)")
        elif snr < WARN_SNR_DB:
            warnings.append(f"noisy (SNR {snr:.0f} dB, floor {floor:.0f} dBFS)")
        if lead < MIN_EDGE_SILENCE_S:
            checks.append(f"speech starts at {lead * 1000:.0f} ms: is the first word whole?")
        elif lead > MAX_EDGE_SILENCE_S:
            warnings.append(f"long lead-in ({lead:.1f} s of silence)")
        if trail < MIN_EDGE_SILENCE_S:
            checks.append(f"speech ends {trail * 1000:.0f} ms before the end: last word whole?")
        elif trail > MAX_EDGE_SILENCE_S:
            warnings.append(f"long tail ({trail:.1f} s of silence)")
        if abs(dc) > 0.02:
            warnings.append(f"DC offset {dc:+.3f}")
    return Quality(
        duration_s=duration,
        peak_dbfs=dbfs(peak),
        rms_dbfs=dbfs(rms),
        dc_offset=dc,
        clipped_samples=clipped,
        clipped_runs=runs,
        leading_silence_s=lead,
        trailing_silence_s=trail,
        noise_floor_dbfs=floor,
        snr_db=snr,
        problems=tuple(problems),
        checks=tuple(checks),
        warnings=tuple(warnings),
    )


def format_row(name: str, q: Quality) -> str:
    parts: list[str] = []
    if q.problems:
        parts.append("UNUSABLE: " + "; ".join(q.problems))
    if q.checks:
        parts.append("LISTEN: " + "; ".join(q.checks))
    if q.warnings:
        parts.append("note: " + "; ".join(q.warnings))
    return (
        f"{name:<8} {q.duration_s:6.2f}s  peak {q.peak_dbfs:6.1f}  rms {q.rms_dbfs:6.1f} dBFS  "
        f"floor {q.noise_floor_dbfs:4.0f}  snr {q.snr_db:3.0f}  clip {q.clipped_runs:>2}  "
        f"lead {q.leading_silence_s:4.2f}s  tail {q.trailing_silence_s:4.2f}s  "
        f"{' | '.join(parts) or 'ok'}"
    )
