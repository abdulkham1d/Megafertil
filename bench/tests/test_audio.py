from __future__ import annotations

import numpy as np
import pytest

from bench.audio import load_audio, resample, to_mono


def test_load_resamples_to_16k_mono(sine_wav) -> None:
    path, duration = sine_wav
    audio = load_audio(path)
    assert audio.sample_rate == 16_000
    assert audio.samples.ndim == 1
    assert audio.samples.dtype == np.float32
    assert audio.duration_s == pytest.approx(duration, abs=0.01)


def test_resample_identity() -> None:
    x = np.ones(100, dtype=np.float32)
    assert resample(x, 16_000, 16_000) is x


def test_resample_ratio() -> None:
    x = np.zeros(48_000, dtype=np.float32)
    assert len(resample(x, 48_000, 16_000)) == 16_000


def test_to_mono_averages_channels() -> None:
    stereo = np.array([[1.0, 3.0], [2.0, 4.0]], dtype=np.float32)
    assert to_mono(stereo).tolist() == [2.0, 3.0]
