# Phase 0 — Validation report

Status: **preliminary — clean condition only, 14 of 20 phrases, CPU.** First run on
2026-09-19 with the owner's iPhone recordings (6 phrases wait for a re-take: ru_08,
ru_10, uz_03, uz_04, uz_07, uz_08 — `bench/RECORDING_PROTOCOL.md`); the phone
condition and the listening test are still to come. The tables below are regenerated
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

Hardware used for the numbers so far: owner's laptop, **CPU only** (i7-12700H, 32 GB;
CTranslate2 4.8.2 int8 via faster-whisper 1.2.1, or torch 2.6 fp32 via transformers
5.2). Latencies are therefore an order of magnitude above what the GPU box will do and
are shown only to compare the candidates with each other; the section 3 budget is
judged in Phase 2b. Re-run on the GPU box: `--device cuda --compute-type float16`.

## 1. STT

WER / CER are corpus-level on normalised text (lowercase, punctuation removed,
digits expanded to words, Uzbek Cyrillic transliterated to Latin so script choice is
not penalised — `bench/text_norm.py`). Latency is whole-utterance file transcription
on the GPU box (streaming partial-result latency is a Phase 2 measurement). `uz-mixed`
rows are the two code-mixed utterances only, scored under uz normalisation.

<!-- BEGIN GENERATED:stt -->
| candidate | backend | lang | condition | n | WER | CER | latency p50 ms | latency p95 ms | RTF p50 |
|---|---|---|---|---|---|---|---|---|---|
| ovozify_whisper_small_uz | faster_whisper | ru | clean | 8 | 26.9% | 14.6% | 2628 | 2725 | 0.36 |
| ovozify_whisper_small_uz | faster_whisper | uz | clean | 6 | 37.5% | 19.0% | 2730 | 2887 | 0.33 |
| ovozify_whisper_small_uz | faster_whisper | uz-mixed | clean | 2 | 59.3% | 40.3% | 2733 | 2836 | 0.33 |
| ovozify_whisper_small_uz | transformers | ru | clean | 8 | 22.6% | 9.1% | 4253 | 5011 | 0.59 |
| ovozify_whisper_small_uz | transformers | uz | clean | 6 | 26.4% | 9.9% | 5398 | 6837 | 0.70 |
| ovozify_whisper_small_uz | transformers | uz-mixed | clean | 2 | 37.0% | 15.2% | 5765 | 6133 | 0.70 |
| rubaistt_v2_medium | faster_whisper | ru | clean | 8 | 102.2% | 91.6% | 3873 | 4210 | 0.54 |
| rubaistt_v2_medium | faster_whisper | uz | clean | 6 | 22.2% | 6.4% | 4462 | 4619 | 0.54 |
| rubaistt_v2_medium | faster_whisper | uz-mixed | clean | 2 | 29.6% | 6.8% | 4462 | 4566 | 0.55 |
| rubaistt_v2_medium | transformers | ru | clean | 8 | 95.7% | 85.7% | 10568 | 11973 | 1.45 |
| rubaistt_v2_medium | transformers | uz | clean | 6 | 20.8% | 6.6% | 12223 | 15381 | 1.56 |
| rubaistt_v2_medium | transformers | uz-mixed | clean | 2 | 25.9% | 6.3% | 12757 | 13368 | 1.56 |
| whisper_large_v3_turbo | faster_whisper | ru | clean | 8 | 9.7% | 6.0% | 5404 | 5856 | 0.72 |
| whisper_large_v3_turbo | faster_whisper | uz | clean | 6 | 94.4% | 31.8% | 6236 | 6578 | 0.78 |
| whisper_large_v3_turbo | faster_whisper | uz-mixed | clean | 2 | 92.6% | 29.3% | 6461 | 6624 | 0.79 |
<!-- END GENERATED:stt -->

Worst utterances per candidate (where the domain words break):

<!-- BEGIN GENERATED:stt_worst -->
| candidate | utterance | WER | reference | hypothesis |
|---|---|---|---|---|
| ovozify_whisper_small_uz | clean/uz_09 | 100% | Здравствуйте, мы уже сдали анализы, spermogramma yaxshi chiqdi, endi nima qilishimiz kerak? | mavjud. mavjud. mavjud. mavjud. mavjud. |
| ovozify_whisper_small_uz | clean/uz_02 | 56% | Erimning spermogrammasida harakatchanlik past, shifokor varikotsele ikkinchi daraja didi. | erimning spemogrammasida harakatchanlik past, shifokor va rekodsella ikkinchi darajada dedi. |
| ovozify_whisper_small_uz | clean/uz_05 | 56% | Quatrefolic nima o'zi, oddiy folat kislotasidan qanday farqi bor? | quotrifillik o‘zi nima, uddiy falod kislotasidan qanday farqi bor? |
| rubaistt_v2_medium | clean/ru_06 | 111% | У меня повышенный гомоцистеин, одиннадцать, это влияет на зачатие? | u menya povyshennyy gomatostein o'n bir. eto vliyat na zachat'i. |
| rubaistt_v2_medium | clean/ru_09 | 108% | Как правильно принимать: три капсулы утром или по одной в течение дня? | kak pravilno prinimat tri kapsuli u dron ili po odno v techenii dnya? |
| rubaistt_v2_medium | clean/ru_09 | 108% | Как правильно принимать: три капсулы утром или по одной в течение дня? | kak pravilno prinimat tri kapsuli u dron ili po dna v techenii dnya |
| whisper_large_v3_turbo | clean/uz_02 | 122% | Erimning spermogrammasida harakatchanlik past, shifokor varikotsele ikkinchi daraja didi. | Erminin spemogrammasa da hareket canlik bas. Šupakor varekatsiayla ikinci derece dhudu. |
| whisper_large_v3_turbo | clean/uz_10 | 120% | Assalomu alekum, erimga Mega Fertil zakaz qilmoqchi edim, dostavka Toshkent bo'yicha bormi va narxi qancha? | As-salamu alaykum. R.M.G.M.G.Firtiqzaq as-xamu alaykum. Dastafki Toshkent boyutche barmah? Naraq qanche? |
| whisper_large_v3_turbo | clean/uz_05 | 100% | Quatrefolic nima o'zi, oddiy folat kislotasidan qanday farqi bor? | Quadrophilic uznimi oddi falot kislatasidana kandai farqa bar? |
<!-- END GENERATED:stt_worst -->

### STT recommendation (preliminary, clean audio)

(a) **Primary uz model: `rubaistt_v2_medium`.** 22 % WER / 6 % CER on the 6 clean Uzbek
phrases (mixed ones 30 % / 7 %) against 38 % / 19 % for the Ovozify small model and
94 % for turbo. It gets the domain words that matter (spermogrammasida, gomotsistein,
varikotsele nearly); Quatrefolic is misheard by every model in both languages
("kvartifilik", "quatrofiliq", "коатрофелк") — the agent must not rely on the STT for
that word (retrieval with fuzzy matching or a phrase-list bias in Phase 2b).

(b) **Russian needs the turbo fallback — not for accuracy, for script.** rubaistt
transcribes Russian phonetically in Latin letters ("zdravstvuyte, my s mujim
planiruyem beremennost'") even with the language forced to ru, so its Russian output
can never hit the Cyrillic KB: 100 % WER by construction. whisper-large-v3-turbo does
Russian at **9.7 % WER / 6.0 % CER** (ru_06 and ru_09 perfect; "варикотели" for
варикоцеле, "Иксе" for ИКСИ are the misses). Decision: language ID per utterance →
uz to rubaistt, ru to turbo, exactly the CLAUDE.md section 4 layout. Open question for
the phone condition: whether the ID itself holds on narrowband audio, and what to do
with Russian fragments inside Uzbek utterances (uz_09: rubaistt romanises them, so the
Russian half of a mixed sentence is lost to retrieval).

(c) **Backend: CTranslate2 (faster-whisper), but not int8 for the small model.** The
converted rubaistt at int8 matches its fp32 transformers run (22.2 % vs 20.8 % uz WER)
and is 2.7× faster on CPU; the Ovozify small model loses 11 points of WER at int8 and
degenerates on uz_09 ("mavjud mavjud mavjud"). Use float16 on the GPU box. The Ovozify
model is dropped from the shortlist unless the phone condition reverses the picture.

## 2. TTS

Time-to-first-audio (TTFA) is what the caller experiences (CLAUDE.md budget: ~200 ms
for the first TTS chunk). Blocking engines (no streaming API) report only total time.
Listener score is the mean of three native speakers rating each clip 1–5
(`bench/results/tts_ratings.csv`, aggregated by `bench/tts/ratings.py`).

<!-- BEGIN GENERATED:tts -->
| candidate | lang | text | n | TTFA p50 ms | TTFA p95 ms | total p50 ms | RTF p50 | listener score (1-5) |
|---|---|---|---|---|---|---|---|---|
| piper_ru_denis | ru | spoken form | 10 | 590 | 734 | 656 | 0.09 | — |
| piper_ru_dmitri | ru | spoken form | 10 | 559 | 1309 | 862 | 0.13 | — |
<!-- END GENERATED:tts -->

### TTS recommendation (partial)

Measured so far: the two CC0 Russian Piper voices on CPU — time-to-first-audio ~0.6 s
for a whole answer synthesised in one call (Phase 2a streams sentence by sentence and
measured ~110 ms per sentence, which is how the agent uses it). Their 20 clips are
blinded in `bench/results/tts/listening_ru/` (`python -m bench.tts.blind --lang ru`);
listeners fill `sheet.csv`, the owner un-blinds with `--unblind`. navoiy (uz),
Qwen3-TTS and Chatterbox (ru) need the GPU box and are not measured yet, so the uz
engine and the ru engine choice beyond "Piper is the guaranteed fallback" stay open.
Number handling: every clip was synthesised from the spoken form (`ru_spoken`); the
engine-normaliser question is answered only once navoiy runs.

## 3. Licenses

See `bench/LICENSES.md`. Summary: every STT candidate and every embedding/LLM/VAD
choice is Apache-2.0 or MIT. For Uzbek TTS only navoiy is license-clear. MMS-TTS
(listed in CLAUDE.md as a fallback) is CC-BY-NC and is dropped. Two of the four
Russian Piper voices are usable (CC0).

## 4. Open items surfaced by Phase 0 (owner decides)

0. Re-record ru_08, ru_10, uz_03, uz_04, uz_07, uz_08 (start cut / too quiet), record
   the phone condition, fill `bench/audio/SPEAKERS.md`, run the listening test.

1. Consented reference speaker for navoiy (voice cloning) — whose voice is the agent?
2. sayro-tts terms of use — request access, read sayro.uz/terms, decide.
3. Confirm Qwen3.5-9B as the LLM (newest ~8B in the Qwen3 generation, Apache-2.0).
4. Uzbek KB: does an official Uzbek version of the 624 entries exist? The uz texts in
   `tts_answers.yaml` are bench-only drafts.
5. Native-speaker review of the 20 phrases and the 10 uz answers before recording.
6. KB inconsistency noticed while picking answers: Q515 says "1 capsule 1–2 times a
   day" while Q72/Q511 imply three capsules a day (180 capsules = 30 days). Not a
   Phase 0 problem, but the client should reconcile it before Phase 1 ingest.
