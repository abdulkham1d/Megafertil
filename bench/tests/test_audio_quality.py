from __future__ import annotations

from types import SimpleNamespace

import numpy as np

import bench.prepare_recordings as prep
from bench.audio import save_wav
from bench.audio_quality import analyse, format_row
from bench.prepare_recordings import check_wavs, map_files

RATE = 16_000


def speech_like(seconds: float, amplitude: float, lead: float = 0.3, tail: float = 0.3):
    """A 220 Hz tone with silence padding — enough for level and edge detection."""
    t = np.arange(int(seconds * RATE)) / RATE
    tone = (amplitude * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    pad_lead = np.zeros(int(lead * RATE), dtype=np.float32)
    pad_tail = np.zeros(int(tail * RATE), dtype=np.float32)
    return np.concatenate([pad_lead, tone, pad_tail])


def test_good_recording_is_usable() -> None:
    q = analyse(speech_like(2.0, 0.5), RATE)
    assert q.usable and not q.warnings
    assert abs(q.duration_s - 2.6) < 1e-3
    assert abs(q.peak_dbfs - (-6.0)) < 0.2
    assert abs(q.rms_dbfs - (-9.0 - 20 * np.log10(np.sqrt(2.6 / 2.0)))) < 0.5
    assert abs(q.leading_silence_s - 0.3) < 0.03 and abs(q.trailing_silence_s - 0.3) < 0.03
    assert q.clipped_samples == 0 and q.clipped_runs == 0
    assert format_row("ru_01", q).endswith("ok")


def test_clipping_and_cut_edges_are_unusable() -> None:
    clipped = np.clip(speech_like(1.5, 1.4), -1.0, 1.0)
    q = analyse(clipped, RATE)
    assert q.clipped_runs > 0 and any(p.startswith("clipping") for p in q.problems)
    cut = speech_like(1.5, 0.5, lead=0.0, tail=0.02)
    q = analyse(cut, RATE)
    assert q.usable and q.verdict == "listen"
    assert any(c.startswith("speech starts at 0 ms") for c in q.checks)
    assert any(c.startswith("speech ends") for c in q.checks)
    assert "LISTEN:" in format_row("x", q)


def test_noise_floor_raises_the_silence_threshold_and_snr_is_reported() -> None:
    rng = np.random.default_rng(0)
    clean = speech_like(1.5, 0.5)
    noise = (0.003 * rng.standard_normal(len(clean))).astype(np.float32)  # ~-50 dBFS
    q = analyse(clean + noise, RATE)
    assert q.usable and q.verdict == "ok"
    assert abs(q.leading_silence_s - 0.3) < 0.05 and abs(q.trailing_silence_s - 0.3) < 0.05
    assert 35 < q.snr_db < 50 and -55 < q.noise_floor_dbfs < -45
    loud_noise = (0.06 * rng.standard_normal(len(clean))).astype(np.float32)  # ~-24 dBFS
    q = analyse(clean + loud_noise, RATE)
    assert q.usable and any(w.startswith("noisy") for w in q.warnings)
    assert abs(q.leading_silence_s - 0.3) < 0.05  # edges still found above the floor
    hopeless = analyse(clean + (0.2 * rng.standard_normal(len(clean))).astype(np.float32), RATE)
    assert any(p.startswith("noise") for p in hopeless.problems)


def test_click_at_the_start_is_not_speech() -> None:
    audio = speech_like(1.5, 0.5)
    audio[100:180] = 0.8  # a 5 ms tap before the lead-in silence
    q = analyse(audio, RATE)
    assert abs(q.leading_silence_s - 0.3) < 0.05 and q.verdict == "ok"


def test_quiet_silent_and_short_files() -> None:
    quiet = analyse(speech_like(1.5, 0.05), RATE)  # peak -26 dBFS
    assert any(p.startswith("too quiet") for p in quiet.problems)
    silent = analyse(np.zeros(RATE * 2, dtype=np.float32), RATE)
    assert "silent file" in silent.problems and silent.peak_dbfs == float("-inf")
    short = analyse(speech_like(0.2, 0.5, lead=0.1, tail=0.1), RATE)
    assert any(p.startswith("too short") for p in short.problems)
    long_tail = analyse(speech_like(1.5, 0.5, tail=4.0), RATE)
    assert long_tail.usable and any(w.startswith("long tail") for w in long_tail.warnings)


def test_map_files_reports_mismatches_without_guessing(tmp_path) -> None:
    for name in ("ru_01.m4a", "ru_02.M4A", "uz_01.m4a", "extra.m4a", "ru_03 (1).m4a", "notes.txt"):
        (tmp_path / name).write_bytes(b"x")
    mapping = map_files(tmp_path, ["ru_01", "ru_02", "ru_03", "uz_01"])
    assert set(mapping.matched) == {"ru_01", "ru_02", "uz_01"}
    assert [p.name for p in mapping.unmatched_files] == ["extra.m4a", "ru_03 (1).m4a"]
    assert mapping.missing_ids == ("ru_03",)
    assert not mapping.clean
    (tmp_path / "ru_01.wav").write_bytes(b"x")
    dup = map_files(tmp_path, ["ru_01"])
    assert [p.name for p in dup.duplicates] == ["ru_01.wav"]
    assert map_files(tmp_path, ["ru_01"], skip={"ru_01.wav"}).duplicates == ()


def test_check_wavs_and_main_check_only(tmp_path, monkeypatch, capsys) -> None:
    save_wav(tmp_path / "ru_01.wav", speech_like(1.5, 0.5), RATE)
    (tmp_path / "ru_02.wav").write_bytes(b"not a wav")
    results = check_wavs(tmp_path, ["ru_01", "ru_02", "ru_03"])
    assert results["ru_01"].usable  # type: ignore[union-attr]
    assert str(results["ru_02"]).startswith("cannot decode")
    assert results["ru_03"] == "missing"

    phrases = SimpleNamespace(phrases=[SimpleNamespace(id="ru_01"), SimpleNamespace(id="ru_02")])
    monkeypatch.setattr(prep, "load_phrases", lambda: phrases)
    (tmp_path / "ru_01.m4a").write_bytes(b"x")
    code = prep.main(["--src", str(tmp_path), "--check-only"])
    out = capsys.readouterr().out
    assert code == 1
    assert (
        "NO FILE FOR ID: ru_02" in out
        and "ru_01.wav" not in out.split("== 1.")[1].split("== 3.")[0]
    )
    assert "1 ok, 0 to listen to, 1 unusable of 2" in out
