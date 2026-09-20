"""Blind the TTS clips for the listening test and un-blind the filled sheets.

    uv run python -m bench.tts.blind --lang ru            # -> bench/results/tts/listening_ru/
    uv run python -m bench.tts.blind --lang ru --unblind  # sheets -> bench/results/tts_ratings.csv

`blind` copies every synthesised clip of the language into one folder under a random
name (`clip_07.wav`), writes `sheet.csv` (listener, clip, score, comment) for the
listeners and `key.csv` (clip, candidate, answer_id) for the owner only. Listeners must
not see the key. `--unblind` reads every `sheet*.csv` in the folder, maps the clips back
through the key and appends the rows to the ratings file that `bench.tts.ratings`
aggregates.
"""

from __future__ import annotations

import argparse
import csv
import random
import shutil
import sys
from pathlib import Path

from bench.config import LANGS, RATINGS_PATH, TTS_RESULTS_DIR, Lang

SHEET_HEADER = ("listener", "clip", "score", "comment")
KEY_HEADER = ("clip", "candidate", "answer_id")
RATINGS_HEADER = ("listener", "candidate", "lang", "answer_id", "score", "comment")


def listening_dir(lang: Lang, results_dir: Path = TTS_RESULTS_DIR) -> Path:
    return results_dir / f"listening_{lang}"


def collect_clips(lang: Lang, results_dir: Path = TTS_RESULTS_DIR) -> list[tuple[str, str, Path]]:
    """-> (candidate, answer_id, wav) for every non-raw clip of the language."""
    clips: list[tuple[str, str, Path]] = []
    for candidate_dir in sorted(p for p in results_dir.iterdir() if p.is_dir()):
        if candidate_dir.name.startswith("listening_"):
            continue
        lang_dir = candidate_dir / lang
        if not lang_dir.is_dir():
            continue
        for wav in sorted(lang_dir.glob("*.wav")):
            if wav.name.endswith(".raw.wav"):
                continue
            clips.append((candidate_dir.name, wav.stem, wav))
    return clips


def blind(lang: Lang, results_dir: Path = TTS_RESULTS_DIR, seed: int | None = None) -> Path:
    clips = collect_clips(lang, results_dir)
    if not clips:
        raise FileNotFoundError(f"no {lang} clips under {results_dir}; run bench.tts.run first")
    out = listening_dir(lang, results_dir)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    order = list(clips)
    random.Random(seed).shuffle(order)
    width = len(str(len(order)))
    with (out / "key.csv").open("w", newline="", encoding="utf-8") as key_file:
        key = csv.writer(key_file)
        key.writerow(KEY_HEADER)
        for i, (candidate, answer_id, wav) in enumerate(order, start=1):
            clip = f"clip_{i:0{width}d}"
            shutil.copyfile(wav, out / f"{clip}.wav")
            key.writerow((clip, candidate, answer_id))
    with (out / "sheet.csv").open("w", newline="", encoding="utf-8") as sheet_file:
        sheet = csv.writer(sheet_file)
        sheet.writerow(SHEET_HEADER)
        for i in range(1, len(order) + 1):
            sheet.writerow(("", f"clip_{i:0{width}d}", "", ""))
    return out


def unblind(
    lang: Lang, results_dir: Path = TTS_RESULTS_DIR, ratings_path: Path = RATINGS_PATH
) -> int:
    """Append the filled sheets' rows to the ratings file. Returns rows written."""
    folder = listening_dir(lang, results_dir)
    with (folder / "key.csv").open(encoding="utf-8") as f:
        key = {row["clip"]: row for row in csv.DictReader(f)}
    rows: list[tuple[str, ...]] = []
    for sheet in sorted(folder.glob("sheet*.csv")):
        with sheet.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if not (row.get("score") or "").strip():
                    continue
                entry = key[row["clip"].strip()]
                rows.append(
                    (
                        row["listener"].strip(),
                        entry["candidate"],
                        lang,
                        entry["answer_id"],
                        row["score"].strip(),
                        (row.get("comment") or "").strip(),
                    )
                )
    ratings_path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not ratings_path.exists()
    with ratings_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(RATINGS_HEADER)
        writer.writerows(rows)
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--lang", choices=LANGS, required=True)
    parser.add_argument("--unblind", action="store_true")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args(argv)
    if args.unblind:
        n = unblind(args.lang)
        print(f"{n} rating(s) appended to {RATINGS_PATH}")
        return 0
    out = blind(args.lang, seed=args.seed)
    clips = len(list(out.glob("clip_*.wav")))
    print(f"{clips} blinded clips -> {out}")
    print("listeners get the clips + sheet.csv; key.csv stays with the owner")
    return 0


if __name__ == "__main__":
    sys.exit(main())
