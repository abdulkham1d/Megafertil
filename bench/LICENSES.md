# Model and runtime licenses

CLAUDE.md section 4: every model in this repo must have its license recorded here,
with a link, before it is used. "Open source on GitHub" is not "commercial use
allowed". Verified 2026-09-17 against the Hugging Face model API (`cardData.license`,
`gated`) and the GitHub repository API (`license.spdx_id`); the Phase 2a rows on
2026-09-19 (HF API and PyPI `license_expression`). Re-verify before Phase 2b; licenses change.

Status legend: **OK** = permissive, commercial use allowed · **UNVERIFIED** = terms not
confirmed in writing, do not ship · **REJECTED** = non-commercial or inaccessible, do
not use even for a demo.

## STT

| Model | License | Commercial | Gated | Status | Link |
|---|---|---|---|---|---|
| islomov/rubaistt_v2_medium | Apache-2.0 | yes | no | OK | https://huggingface.co/islomov/rubaistt_v2_medium |
| OvozifyLabs/whisper-small-uz-v1 | Apache-2.0 | yes | no | OK | https://huggingface.co/OvozifyLabs/whisper-small-uz-v1 |
| openai/whisper-large-v3-turbo | MIT | yes | no | OK | https://huggingface.co/openai/whisper-large-v3-turbo |
| Systran/faster-whisper-small (CTranslate2 conversion of openai/whisper-small; Phase 2a CPU STT) | MIT | yes | no | OK | https://huggingface.co/Systran/faster-whisper-small |

## VAD

| Model | License | Commercial | Gated | Status | Link |
|---|---|---|---|---|---|
| snakers4/silero-vad | MIT | yes | no | OK | https://github.com/snakers4/silero-vad |

## TTS — Uzbek

| Model | License | Commercial | Gated | Status | Link |
|---|---|---|---|---|---|
| aisha-org/navoiy-tts (checkpoint `emotion_600h_joint.pt`) | Apache-2.0 | yes | no | OK | https://huggingface.co/aisha-org/navoiy-tts |
| FunAudioLLM/CosyVoice2-0.5B (navoiy base model) | Apache-2.0 | yes | no | OK | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B |
| FunAudioLLM/CosyVoice (navoiy runtime) | Apache-2.0 | yes | — | OK | https://github.com/FunAudioLLM/CosyVoice |
| uzlm/sayro-tts-1.7B | other: "sayro-terms-of-use" | **unknown** | yes, manual review | UNVERIFIED | https://huggingface.co/uzlm/sayro-tts-1.7B |
| Saidakmal02/Uzbek_TTS | — | — | HTTP 401 (private or removed) | REJECTED | https://huggingface.co/Saidakmal02/Uzbek_TTS |
| facebook/mms-tts-uzb-script_cyrillic | CC-BY-NC-4.0 | **no** | no | REJECTED | https://huggingface.co/facebook/mms-tts-uzb-script_cyrillic |
| MuzaffarSharofitdinov/mms-tts-uzbek-finetuned (VITS fine-tune of the MMS model above on Common Voice uz; checked 2026-10-05) | none declared; inherits CC-BY-NC-4.0 from its base | **no** | no | REJECTED | https://huggingface.co/MuzaffarSharofitdinov/mms-tts-uzbek-finetuned |

Notes
- navoiy clones a voice from a reference WAV. The reference speaker must give
  written consent; that recording becomes the agent's voice. Open decision for the owner.
- sayro: the model card says premium/commercial versions are sold via sayro.uz; the
  open weights are under custom terms behind a manual access gate. sayro.uz/terms
  was unreachable (connection refused) on 2026-09-17. The owner must request access,
  read the terms, and paste the commercial-use clause here before the candidate is
  run without `--allow-unverified`.
- MMS-TTS (all languages, uz and ru) is CC-BY-NC-4.0: **not** a last resort, not
  usable at all. CLAUDE.md section 4 listed it as a fallback; that line is superseded.

## TTS — Russian

| Model | License | Commercial | Gated | Status | Link |
|---|---|---|---|---|---|
| Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice | Apache-2.0 | yes | no | OK | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice |
| Qwen/Qwen3-TTS-12Hz-1.7B-Base | Apache-2.0 | yes | no | OK (fine-tune base) | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base |
| Qwen/Qwen3-TTS-12Hz-0.6B-Base | Apache-2.0 | yes | no | OK (smaller option) | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base |
| QwenLM/Qwen3-TTS (runtime, `qwen-tts`) | Apache-2.0 | yes | — | OK | https://github.com/QwenLM/Qwen3-TTS |
| ResembleAI/chatterbox (Multilingual) | MIT | yes | no | OK | https://huggingface.co/ResembleAI/chatterbox |
| resemble-ai/chatterbox (runtime) | MIT | yes | — | OK | https://github.com/resemble-ai/chatterbox |
| rhasspy/piper-voices `ru_RU-denis-medium` | CC0 | yes | no | OK | https://huggingface.co/rhasspy/piper-voices/tree/main/ru/ru_RU/denis/medium |
| rhasspy/piper-voices `ru_RU-dmitri-medium` | CC0 | yes | no | OK | https://huggingface.co/rhasspy/piper-voices/tree/main/ru/ru_RU/dmitri/medium |
| rhasspy/piper-voices `ru_RU-irina-medium` | Unknown (MODEL_CARD) | **unknown** | no | REJECTED | https://huggingface.co/rhasspy/piper-voices/tree/main/ru/ru_RU/irina/medium |
| rhasspy/piper-voices `ru_RU-ruslan-medium` | CC-BY-NC-SA-4.0 | **no** | no | REJECTED | https://huggingface.co/rhasspy/piper-voices/tree/main/ru/ru_RU/ruslan/medium |
| rhasspy/piper (runtime, archived 2025) | MIT | yes | — | OK | https://github.com/rhasspy/piper |
| OHF-Voice/piper1-gpl (maintained successor runtime) | GPL-3.0 | yes, server-side use is fine; do not distribute a combined binary | — | OK with note | https://github.com/OHF-Voice/piper1-gpl |
| facebook/mms-tts-rus | CC-BY-NC-4.0 | **no** | no | REJECTED | https://huggingface.co/facebook/mms-tts-rus |

Language support (from the model cards): Qwen3-TTS lists ten languages including
Russian, not Uzbek. Chatterbox Multilingual lists 23 languages including Russian, not
Uzbek. So the Russian and Uzbek voices will be different engines; per-utterance
language ID picks the engine (CLAUDE.md section 3).

## LLM

| Model | License | Commercial | Gated | Status | Link |
|---|---|---|---|---|---|
| Qwen/Qwen3.5-9B | Apache-2.0 | yes | no | OK (proposed) | https://huggingface.co/Qwen/Qwen3.5-9B |
| Qwen/Qwen3.5-4B | Apache-2.0 | yes | no | OK (latency fallback) | https://huggingface.co/Qwen/Qwen3.5-4B |
| vllm-project/vllm (serving) | Apache-2.0 | yes | — | OK | https://github.com/vllm-project/vllm |

Why Qwen3.5-9B: CLAUDE.md asks for the newest Qwen3-generation instruct model at
~8B. As of 2026-09-17 the Qwen hub has Qwen3.5-9B (March 2026), Qwen3.6-27B/35B-A3B
(April 2026) and Qwen3.8-27B (August 2026); the 3.6 and 3.8 lines have no ~8B dense
variant, and a 27B model at INT4 (~15 GB) cannot share a 24 GB card with STT and TTS.
Qwen3.5-9B is the only ~8B model in the generation. It is a natively multimodal
checkpoint (pipeline tag image-text-to-text); text-only use through vLLM is standard.
Owner confirms before Phase 1 (CLAUDE.md section 12: no silent swaps).

## Embeddings

| Model | License | Commercial | Gated | Status | Link |
|---|---|---|---|---|---|
| intfloat/multilingual-e5-large | MIT | yes | no | OK | https://huggingface.co/intfloat/multilingual-e5-large |
| BAAI/bge-m3 | MIT | yes | no | OK | https://huggingface.co/BAAI/bge-m3 |

## Orchestration and inference runtimes

| Component | License | Link |
|---|---|---|
| pipecat-ai/pipecat | BSD-2-Clause | https://github.com/pipecat-ai/pipecat |
| SYSTRAN/faster-whisper | MIT | https://github.com/SYSTRAN/faster-whisper |
| OpenNMT/CTranslate2 | MIT | https://github.com/OpenNMT/CTranslate2 |
| transformers (Hugging Face) | Apache-2.0 | https://github.com/huggingface/transformers |
| piper-tts 1.8 on PyPI (OHF-Voice/piper1-gpl; Phase 2a TTS runtime, in-process, server-side only) | GPL-3.0-or-later (PyPI `license_expression`, verified 2026-09-19) | https://pypi.org/project/piper-tts/ |
| PyAudio (local mic/speaker transport) | MIT | https://pypi.org/project/PyAudio/ |
| onnxruntime (Silero VAD, Piper inference) | MIT | https://github.com/microsoft/onnxruntime |

## Rejected: the license traps CLAUDE.md warned about

Confirmed non-commercial; never add these to `bench/candidates.py`
(`bench/tests/test_candidates.py` checks).

| Model | License | Link |
|---|---|---|
| coqui/XTTS-v2 | Coqui Public Model License (non-commercial) | https://huggingface.co/coqui/XTTS-v2 |
| fishaudio/fish-speech-1.5 | CC-BY-NC-SA-4.0 | https://huggingface.co/fishaudio/fish-speech-1.5 |
| SWivid/F5-TTS | CC-BY-NC-4.0 | https://huggingface.co/SWivid/F5-TTS |
| facebook/mms-tts-* | CC-BY-NC-4.0 | https://huggingface.co/facebook/mms-tts-rus |
| rhasspy/piper-voices `ru_RU-ruslan-medium` | CC-BY-NC-SA-4.0 | see above |
| rhasspy/piper-voices `ru_RU-irina-medium` | unknown | see above |
| Saidakmal02/Uzbek_TTS | inaccessible | see above |
