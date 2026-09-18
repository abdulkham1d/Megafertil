from __future__ import annotations

import numpy as np

import bench.config as config
from bench.audio import save_wav
from bench.check_audio import inspect_all, main


def test_inspect_all_reports_missing_and_present(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(config, "AUDIO_DIR", tmp_path)
    save_wav(tmp_path / "clean" / "ru_01.wav", np.zeros(16_000, dtype=np.float32), 16_000)
    (tmp_path / "phone").mkdir()
    (tmp_path / "phone" / "ru_01.wav").write_bytes(b"not a wav")
    infos = {(i.condition, i.phrase_id): i for i in inspect_all()}
    assert len(infos) == 40
    ok = infos[("clean", "ru_01")]
    assert ok.present and ok.sample_rate == 16_000 and abs(ok.duration_s - 1.0) < 1e-6
    assert infos[("clean", "uz_01")].error == "missing"
    broken = infos[("phone", "ru_01")]
    assert broken.present and broken.error not in (None, "missing")
    assert main() == 1
