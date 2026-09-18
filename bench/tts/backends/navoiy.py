"""aisha-org/navoiy-tts: CosyVoice2-0.5B LLM fine-tune for Uzbek.

Mirrors the model card's inference.py (fetched 2026-09-17). Requires:
  NAVOIY_COSYVOICE_DIR   checkout of github.com/FunAudioLLM/CosyVoice (Apache-2.0)
  NAVOIY_BASE_MODEL_DIR  downloaded FunAudioLLM/CosyVoice2-0.5B
  NAVOIY_REPO_DIR        downloaded aisha-org/navoiy-tts (checkpoint, emotions json, uztts/)
  NAVOIY_REFERENCE_WAV   a CONSENTED reference speaker recording (this engine clones a voice)

The reference speaker is a product decision: whoever's voice this is becomes the
agent's voice. Record a consent form before using anyone's recording here.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from bench.candidates import TTSCandidate
from bench.config import Lang
from bench.tts.backends import Synthesis, collect_stream

_SAMPLE_RATE = 24_000


def _env_path(name: str) -> Path:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"{name} is not set; see bench/tts/backends/navoiy.py")
    path = Path(value)
    if not path.exists():
        raise FileNotFoundError(f"{name}={path} does not exist")
    return path


def _unwrap_state_dict(value):
    if not isinstance(value, dict):
        return value
    for key in ("state_dict", "model", "llm"):
        nested = value.get(key)
        if isinstance(nested, dict):
            return _unwrap_state_dict(nested)
    return value


def _emotion_instruction(repo_dir: Path, emotion: str) -> str:
    entries = json.loads((repo_dir / "emotions_40h.json").read_text(encoding="utf-8"))
    for entry in entries:
        names = {
            entry["uz"].lower(),
            *entry["tag"].replace("[", " ").replace("]", " ").lower().split(),
        }
        if emotion.lower() in names:
            return entry["instruct"].strip() + "<|endofprompt|>"
    raise ValueError(f"unknown navoiy emotion {emotion!r}")


class NavoiyTTS:
    name = "navoiy"

    def __init__(self, candidate: TTSCandidate):
        cosyvoice_dir = _env_path("NAVOIY_COSYVOICE_DIR")
        base_model_dir = _env_path("NAVOIY_BASE_MODEL_DIR")
        repo_dir = _env_path("NAVOIY_REPO_DIR")
        self._reference = _env_path("NAVOIY_REFERENCE_WAV")
        sys.path.insert(0, str(cosyvoice_dir))
        sys.path.insert(0, str(cosyvoice_dir / "third_party" / "Matcha-TTS"))
        sys.path.insert(0, str(repo_dir))

        import torch
        from cosyvoice.cli.cosyvoice import CosyVoice2
        from uztts.normalize import normalize

        self._normalize = normalize
        self._model = CosyVoice2(str(base_model_dir), load_jit=False, load_trt=False, fp16=True)
        state = torch.load(
            repo_dir / "emotion_600h_joint.pt", map_location="cpu", weights_only=True
        )
        self._model.model.llm.load_state_dict(_unwrap_state_dict(state), strict=False)
        self._model.model.llm.eval()
        self._instruction = _emotion_instruction(
            repo_dir, str(candidate.params.get("emotion", "calm"))
        )
        self._speed = float(candidate.params.get("speed", 1.0))

    def synthesize(self, text: str, lang: Lang) -> Synthesis:
        import torch

        if lang != "uz":
            raise ValueError("navoiy is Uzbek-only")
        normalised = self._normalize(text, mode="infer")

        def chunks():
            with torch.inference_mode():
                for result in self._model.inference_instruct2(
                    normalised,
                    self._instruction,
                    str(self._reference),
                    stream=True,
                    speed=self._speed,
                ):
                    yield result["tts_speech"].detach().cpu().numpy().reshape(-1)

        return collect_stream(chunks(), _SAMPLE_RATE)
