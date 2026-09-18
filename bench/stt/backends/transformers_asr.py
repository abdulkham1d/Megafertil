"""Hugging Face `transformers` ASR pipeline. Works with any Whisper fine-tune straight from
the hub, so it is the accuracy baseline. Production latency is measured with the
CTranslate2 backend (faster_whisper.py) after conversion."""

from __future__ import annotations

from bench.audio import Audio
from bench.candidates import STTCandidate
from bench.config import Lang

_WHISPER_LANG = {"uz": "uzbek", "ru": "russian"}


class TransformersASR:
    name = "transformers"

    def __init__(
        self, candidate: STTCandidate, device: str = "cuda", compute_type: str = "float16"
    ):
        import torch
        from transformers import pipeline

        dtype = (
            torch.float16
            if compute_type == "float16" and device.startswith("cuda")
            else torch.float32
        )
        self._force_language = bool(candidate.params.get("force_language", True))
        self._pipe = pipeline(
            "automatic-speech-recognition",
            model=candidate.hf_id,
            torch_dtype=dtype,
            device=0 if device.startswith("cuda") else -1,
            chunk_length_s=30,
        )

    def transcribe(self, audio: Audio, lang: Lang) -> str:
        generate_kwargs: dict[str, object] = {"task": "transcribe"}
        if self._force_language:
            generate_kwargs["language"] = _WHISPER_LANG[lang]
        out = self._pipe(
            {"raw": audio.samples, "sampling_rate": audio.sample_rate},
            generate_kwargs=generate_kwargs,
        )
        return str(out["text"]).strip()
