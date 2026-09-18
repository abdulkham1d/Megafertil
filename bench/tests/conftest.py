from __future__ import annotations

import numpy as np
import pytest

from bench.audio import save_wav


@pytest.fixture
def sine_wav(tmp_path):
    """Write a 0.5 s 440 Hz sine at 48 kHz stereo; returns (path, duration_s)."""
    rate = 48_000
    t = np.arange(int(0.5 * rate)) / rate
    mono = 0.3 * np.sin(2 * np.pi * 440 * t).astype(np.float32)
    stereo = np.stack([mono, mono], axis=1)
    path = tmp_path / "sine.wav"
    save_wav(path, stereo, rate)
    return path, 0.5
