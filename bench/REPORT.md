# Phase 0 — Validation report

Status: **harness ready, measurements pending.** The tables below are regenerated
by `uv run python -m bench.report` from `bench/results/`; the recommendation text
under each table is written by hand after the numbers are in. Phase 0 is done when
every table has numbers, every layer has a recommendation, and the owner has
reviewed this file (CLAUDE.md section 11).

Inputs
- 20 phrases (10 uz, 10 ru, 2 of the uz ones code-mixed): `bench/data/phrases.yaml`
- recorded twice each: clean (studio/mic) and phone (through a real call to the SIM):
  `bench/RECORDING_PROTOCOL.md`
- 10 KB answers for TTS in ru and uz: `bench/data/tts_answers.yaml`
- license audit: `bench/LICENSES.md`

Hardware used for the numbers: _fill in (GPU model, VRAM, driver, CUDA, torch versions)_.

## 1. STT

WER / CER are corpus-level on normalised text (lowercase, punctuation removed,
digits expanded to words, Uzbek Cyrillic transliterated to Latin so script choice is
not penalised — `bench/text_norm.py`). Latency is whole-utterance file transcription
on the GPU box (streaming partial-result latency is a Phase 2 measurement). `uz-mixed`
rows are the two code-mixed utterances only, scored under uz normalisation.

<!-- BEGIN GENERATED:stt -->
_No results yet. Run the benchmark (bench/README.md) and re-run `python -m bench.report`._
<!-- END GENERATED:stt -->

Worst utterances per candidate (where the domain words break):

<!-- BEGIN GENERATED:stt_worst -->
_No results yet. Run the benchmark (bench/README.md) and re-run `python -m bench.report`._
<!-- END GENERATED:stt_worst -->

### STT recommendation

_Pending numbers. Decide: (a) primary uz model, (b) whether Russian needs the
whisper-large-v3-turbo fallback, i.e. is the uz fine-tune's ru WER on phone audio
acceptable, (c) which backend (transformers vs CTranslate2) and compute type meets
the ~200 ms STT budget from CLAUDE.md section 3._

## 2. TTS

Time-to-first-audio (TTFA) is what the caller experiences (CLAUDE.md budget: ~200 ms
for the first TTS chunk). Blocking engines (no streaming API) report only total time.
Listener score is the mean of three native speakers rating each clip 1–5
(`bench/results/tts_ratings.csv`, aggregated by `bench/tts/ratings.py`).

<!-- BEGIN GENERATED:tts -->
_No results yet. Run the benchmark (bench/README.md) and re-run `python -m bench.report`._
<!-- END GENERATED:tts -->

### TTS recommendation

_Pending numbers and listening test. Decide per language: uz engine (navoiy is the
only license-clear candidate; sayro only if its terms are confirmed), ru engine
(Qwen3-TTS vs Chatterbox vs Piper), and whether the engine's own number/date
normaliser can be trusted or the agent must always send the spoken form._

## 3. Licenses

See `bench/LICENSES.md`. Summary: every STT candidate and every embedding/LLM/VAD
choice is Apache-2.0 or MIT. For Uzbek TTS only navoiy is license-clear. MMS-TTS
(listed in CLAUDE.md as a fallback) is CC-BY-NC and is dropped. Two of the four
Russian Piper voices are usable (CC0).

## 4. Open items surfaced by Phase 0 (owner decides)

1. Consented reference speaker for navoiy (voice cloning) — whose voice is the agent?
2. sayro-tts terms of use — request access, read sayro.uz/terms, decide.
3. Confirm Qwen3.5-9B as the LLM (newest ~8B in the Qwen3 generation, Apache-2.0).
4. Uzbek KB: does an official Uzbek version of the 624 entries exist? The uz texts in
   `tts_answers.yaml` are bench-only drafts.
5. Native-speaker review of the 20 phrases and the 10 uz answers before recording.
6. KB inconsistency noticed while picking answers: Q515 says "1 capsule 1–2 times a
   day" while Q72/Q511 imply three capsules a day (180 capsules = 30 days). Not a
   Phase 0 problem, but the client should reconcile it before Phase 1 ingest.
