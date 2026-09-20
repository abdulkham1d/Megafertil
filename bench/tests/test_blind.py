from __future__ import annotations

import csv

import numpy as np

from bench.audio import save_wav
from bench.tts.blind import blind, collect_clips, unblind


def _clip(path, seconds=0.2):
    save_wav(path, np.zeros(int(16_000 * seconds), dtype=np.float32), 16_000)


def test_blind_shuffles_and_unblind_restores(tmp_path) -> None:
    results = tmp_path / "tts"
    for candidate in ("piper_ru_denis", "piper_ru_dmitri"):
        for answer in ("kb_003", "kb_009"):
            _clip(results / candidate / "ru" / f"{answer}.wav")
    _clip(results / "piper_ru_denis" / "ru" / "kb_003.raw.wav")  # raw clips are not rated
    _clip(results / "navoiy" / "uz" / "kb_003.wav")  # other language, not included

    assert len(collect_clips("ru", results)) == 4
    out = blind("ru", results, seed=1)
    clips = sorted(p.name for p in out.glob("clip_*.wav"))
    assert clips == ["clip_1.wav", "clip_2.wav", "clip_3.wav", "clip_4.wav"]
    with (out / "key.csv").open(encoding="utf-8") as f:
        key = list(csv.DictReader(f))
    assert {(r["candidate"], r["answer_id"]) for r in key} == {
        ("piper_ru_denis", "kb_003"),
        ("piper_ru_denis", "kb_009"),
        ("piper_ru_dmitri", "kb_003"),
        ("piper_ru_dmitri", "kb_009"),
    }
    with (out / "sheet.csv").open(encoding="utf-8") as f:
        sheet = list(csv.DictReader(f))
    assert [r["clip"] for r in sheet] == ["clip_1", "clip_2", "clip_3", "clip_4"]
    assert all(r["score"] == "" for r in sheet)

    # two listeners fill the sheet; one leaves a clip blank
    with (out / "sheet_L1.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(("listener", "clip", "score", "comment"))
        w.writerow(("L1", "clip_1", "4", "ok"))
        w.writerow(("L1", "clip_2", "", ""))
    with (out / "sheet_L2.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(("listener", "clip", "score", "comment"))
        w.writerow(("L2", "clip_1", "5", ""))
    ratings = tmp_path / "tts_ratings.csv"
    assert unblind("ru", results, ratings) == 2
    with ratings.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    first = next(r for r in key if r["clip"] == "clip_1")
    assert rows[0] == {
        "listener": "L1",
        "candidate": first["candidate"],
        "lang": "ru",
        "answer_id": first["answer_id"],
        "score": "4",
        "comment": "ok",
    }
    assert rows[1]["listener"] == "L2" and rows[1]["score"] == "5"
    assert unblind("ru", results, ratings) == 2  # appends again (owner dedups by listener)
