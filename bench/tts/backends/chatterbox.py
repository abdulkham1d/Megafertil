"""ResembleAI Chatterbox Multilingual (MIT). API from the model card (fetched 2026-09-17):

    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    model = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
    wav = model.generate(text, language_id="ru")   # torch tensor (1, n), rate model.sr

Non-streaming: ttfa_ms is None, only total_ms is measured.
"""

from __future__ import annotations

from bench.candidates import TTSCandidate
from bench.config import Lang
from bench.tts.backends import Synthesis, collect_blocking


class ChatterboxTTS:
    name = "chatterbox"

    def __init__(self, candidate: TTSCandidate, device: str = "cuda"):
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        self._model = ChatterboxMultilingualTTS.from_pretrained(device=device)
        self._language_id = str(candidate.params.get("language_id", "ru"))
        self._prompt = candidate.params.get("audio_prompt_path")

    def synthesize(self, text: str, lang: Lang) -> Synthesis:
        kwargs: dict[str, object] = {"language_id": self._language_id}
        if self._prompt:
            kwargs["audio_prompt_path"] = str(self._prompt)

        def produce():
            wav = self._model.generate(text, **kwargs)
            return wav.detach().cpu().numpy() if hasattr(wav, "detach") else wav

        return collect_blocking(produce, lambda _wav: self._model.sr)
