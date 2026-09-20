# Recording protocol — Phase 0 phrase set

Goal: the same 20 utterances twice — once clean, once through a real phone call — so
the STT table shows how much the telephone channel costs each model. Phone audio is
8 kHz narrowband with codec artefacts; models that look fine on clean audio can
collapse on it.

## Before recording

1. A native speaker reads every line in `bench/data/phrases.yaml` aloud once and
   fixes anything unnatural **in the YAML**. The reference transcript is the contract;
   the recording must match it word for word.
2. Speakers: at least one female and one male voice per language if possible (the
   callers will be both). Note who read what in `bench/audio/SPEAKERS.md` (first name
   or initials, sex, approximate age, language, dialect/region). No other personal data.
3. Speak at normal conversational pace, as a caller would. No reading voice.

## Clean condition

- Quiet room, phone or laptop mic held ~20 cm away, or a USB mic.
- Any app that saves WAV. 16 kHz or 48 kHz mono is fine; the harness resamples.
- One file per phrase: `bench/audio/clean/<phrase id>.wav` (e.g. `clean/uz_03.wav`).
- Trim to about 0.3 s of silence before and after the utterance.

## Phone condition

- Caller uses a mobile on a normal cellular call to the project SIM.
- The SIM side records the far end (the caller). Options: a phone with call
  recording, or answer on a computer softphone and record the incoming stream.
  Do **not** re-play the clean files into a phone; a person must speak the phrase
  into a handset so the codec, mic and network are real.
- Read the 20 phrases in one call, then cut the recording into one file per phrase:
  `bench/audio/phone/<phrase id>.wav`. Keep whatever sample rate the recorder gives.
- If a phrase was misread, re-record it in a new call; never patch audio.

## Leave air around the phrase

Start the recorder, wait half a second, speak, wait half a second, stop. Do not trim
the files tightly in the phone app: the first batch (2026-09-19) had 13 of 20 files
starting within 40-80 ms of the first word and the first consonant was lost on several
("Сколько" heard as "только", "Можно оформить" as "Формит"). Untrimmed is fine — the
harness handles up to 3 s of silence at either end.

## Conversion helper

Drop the phone files (M4A, any format ffmpeg reads) into `bench/data/recordings/`,
named by phrase id (`ru_01.m4a`), then:

```bash
uv run python -m bench.prepare_recordings
```

It reports filenames that match no id and ids without a file (no guessing), converts
each matched file to 16 kHz mono PCM-16 `<id>.wav`, moves the originals into
`bench/data/recordings/originals/`, and prints the quality report (duration, peak and
RMS level, noise floor and SNR, clipping, silence at the edges, verdict `ok` /
`LISTEN` / `UNUSABLE`). Needs ffmpeg (winget `Gyan.FFmpeg` on Windows). Copy the
usable WAVs into `bench/audio/clean/` or `bench/audio/phone/` yourself — the condition
is not something the script can know.

Single file by hand:

```bash
ffmpeg -i input.m4a -ac 1 -ar 16000 bench/audio/clean/ru_01.wav
```

## Check before running the benchmark

```bash
uv run python -m bench.check_audio
```

prints which phrase ids have recordings in each condition with the same quality line,
and fails if a file cannot be decoded or is unusable.
