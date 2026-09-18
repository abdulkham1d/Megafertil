"""Qwen3-TTS (Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice) and its Uzbek fine-tune uzlm/sayro-tts-1.7B.

API from the model card (fetched 2026-09-17), package `qwen-tts`:

    model = Qwen3TTSModel.from_pretrained(hf_id, device_map="cuda:0", dtype=torch.bfloat16)
    wavs, sr = model.generate_custom_voice(
        text=..., language="Russian", speaker="Ryan", instruct=...
    )

Streaming generation is advertised for Qwen3-TTS but the streaming entry point is not
in the card snippet, so this adapter times the blocking call (ttfa_ms=None). If the
streaming API is confirmed on the box, switch to collect_stream so TTFA is real.
"""

from __future__ import annotations

from bench.candidates import TTSCandidate
from bench.config import Lang
from bench.tts.backends import Synthesis, collect_blocking


def _device_map(device: str) -> str:
    """'cuda' -> 'cuda:0'; 'cuda:1' and 'cpu' pass through unchanged."""
    if device == "cpu" or ":" in device:
        return device
    return f"{device}:0"


class Qwen3TTS:
    name = "qwen3_tts"

    def __init__(self, candidate: TTSCandidate, device: str = "cuda"):
        import torch
        from qwen_tts import Qwen3TTSModel

        self._model = Qwen3TTSModel.from_pretrained(
            candidate.hf_id,
            device_map=_device_map(device),
            dtype=torch.bfloat16 if device != "cpu" else torch.float32,
        )
        self._language = str(candidate.params.get("language", "Russian"))
        self._speaker = candidate.params.get("speaker")
        self._instruct = candidate.params.get("instruct")

    def synthesize(self, text: str, lang: Lang) -> Synthesis:
        kwargs: dict[str, object] = {"text": text, "language": self._language}
        if self._speaker:
            kwargs["speaker"] = self._speaker
        if self._instruct:
            kwargs["instruct"] = self._instruct
        holder: dict[str, int] = {}

        def produce():
            wavs, sr = self._model.generate_custom_voice(**kwargs)
            holder["sr"] = int(sr)
            wav = wavs[0]
            return wav.detach().cpu().numpy() if hasattr(wav, "detach") else wav

        return collect_blocking(produce, lambda _wav: holder["sr"])
