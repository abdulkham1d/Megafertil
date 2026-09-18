# bench/ — Phase 0 validation harness

No product code lives here. This directory answers one question per layer of the
stack — *which STT, which TTS, under which license, at what latency* — with numbers
in `REPORT.md`. Phase 1 does not start until the owner has reviewed that report
(CLAUDE.md sections 11–12).

## What is in here

| Path | Purpose |
|---|---|
| `data/phrases.yaml` | 20 reference transcripts (10 uz, 10 ru) with the domain words |
| `data/tts_answers.yaml` | 10 KB answers in ru (verbatim + spoken form) and uz (draft) |
| `data/ratings_template.csv` | header for the listener rating sheet |
| `RECORDING_PROTOCOL.md` | how to record the clean and phone conditions |
| `LICENSES.md` | license audit for every model and runtime, with links |
| `REPORT.md` | tables (generated) + recommendations (hand-written) |
| `candidates.py` | registry of STT/TTS candidates with license status |
| `text_norm.py`, `numbers.py`, `uz_translit.py`, `metrics.py` | scoring |
| `stt/run.py`, `stt/convert.py` | STT benchmark and CTranslate2 conversion |
| `tts/run.py`, `tts/ratings.py` | TTS benchmark and listener-rating aggregation |
| `report.py` | rebuilds the tables in `REPORT.md` |
| `scripts/download_models.sh` | fetches the license-verified weights |
| `tests/` | unit tests for everything that does not need a GPU |

## Setup

Laptop (tests, scoring, report — no models):

```bash
uv sync
uv run pytest
```

GPU box (all candidates):

```bash
uv sync --extra stt --extra tts
uv pip install qwen-tts                      # Qwen3-TTS runtime (Apache-2.0)
bench/scripts/download_models.sh              # ~12 GB total, nothing > 5 GB per model
```

navoiy (Uzbek TTS) runs on the upstream CosyVoice code, which is cloned by the
download script; install its requirements into the same environment:

```bash
uv pip install -r models/CosyVoice/requirements.txt
```

Then export the four `NAVOIY_*` variables the download script prints. The
reference-speaker WAV must be a **consented** recording — this engine clones a voice.

## Run order

1. Record the phrases per `RECORDING_PROTOCOL.md`, then check the inventory:

   ```bash
   uv run python -m bench.check_audio
   ```

2. STT — every candidate, both conditions. The transformers backend is the accuracy
   baseline; convert the fine-tunes to CTranslate2 and re-run for production latency:

   ```bash
   uv run python -m bench.stt.run --candidate all
   uv run python -m bench.stt.convert rubaistt_v2_medium
   uv run python -m bench.stt.convert ovozify_whisper_small_uz
   uv run python -m bench.stt.run --candidate all --backend faster_whisper
   ```

3. TTS — synthesise the 10 answers per engine (and once with the raw KB text to see
   how each engine handles digits and symbols on its own):

   ```bash
   uv run python -m bench.tts.run --candidate all
   uv run python -m bench.tts.run --candidate all --raw
   uv run python -m bench.tts.run --candidate piper_ru_denis piper_ru_dmitri --device cpu
   ```

   Clips land in `results/tts/<candidate>/<lang>/`. Give each of the three native
   listeners the clips **without** telling them which engine is which (rename or
   shuffle a copy), collect scores 1–5 into `results/tts_ratings.csv`
   (columns in `data/ratings_template.csv`), then:

   ```bash
   uv run python -m bench.tts.ratings
   ```

4. Rebuild the report tables and write the recommendations by hand:

   ```bash
   uv run python -m bench.report
   ```

## Rules enforced by the harness

- A candidate whose license is not verified (`license_status != "ok"` in
  `candidates.py`) refuses to run without `--allow-unverified`. Non-commercial models
  are not in the registry at all; `tests/test_candidates.py` keeps it that way and
  checks every registered model has a row in `LICENSES.md`.
- Reference transcripts must spell numbers in words (validated on load).
- Every required domain term must appear in at least one phrase per language.

## Definition of done (CLAUDE.md section 11)

`REPORT.md` has the STT table (clean vs phone, WER/CER/latency per candidate), the
TTS table (TTFA + listener scores per candidate and language), a recommendation per
layer, `LICENSES.md` is complete, and the owner has reviewed it.
