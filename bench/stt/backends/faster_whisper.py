"""faster-whisper (CTranslate2) backend: the runtime the product will use.

Stock Whisper sizes ("large-v3-turbo") download a ready CT2 model. Hub fine-tunes in
transformers format must be converted once with `python -m bench.stt.convert <id>`,
which writes MODELS_DIR/ct2/<candidate id>/.
"""

from __future__ import annotations

from pathlib import Path

from bench.audio import Audio
from bench.candidates import STTCandidate
from bench.config import MODELS_DIR, Lang


def ct2_dir(candidate: STTCandidate) -> Path:
    return MODELS_DIR / "ct2" / candidate.id


def model_ref(candidate: STTCandidate) -> str:
    """What to hand to WhisperModel: a stock size name, or the converted local directory."""
    stock = candidate.params.get("faster_whisper_model")
    if stock:
        return str(stock)
    local = ct2_dir(candidate)
    if not (local / "model.bin").exists():
        raise FileNotFoundError(
            f"{candidate.id}: no CTranslate2 model at {local}. "
            f"Run: uv run python -m bench.stt.convert {candidate.id}"
        )
    return str(local)


class FasterWhisperASR:
    name = "faster_whisper"

    def __init__(
        self, candidate: STTCandidate, device: str = "cuda", compute_type: str = "float16"
    ):
        from faster_whisper import WhisperModel

        self._force_language = bool(candidate.params.get("force_language", True))
        self._model = WhisperModel(model_ref(candidate), device=device, compute_type=compute_type)

    def transcribe(self, audio: Audio, lang: Lang) -> str:
        segments, _info = self._model.transcribe(
            audio.samples,
            language=lang if self._force_language else None,
            task="transcribe",
            beam_size=5,
            vad_filter=False,
            condition_on_previous_text=False,
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
