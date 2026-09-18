"""Registry of STT and TTS candidates under evaluation.

CLAUDE.md section 4: every model must have its license recorded in bench/LICENSES.md
before it is used. This module is the machine-readable half of that table:
`license_status="ok"` means the license was verified as commercial-use friendly with
a link in LICENSES.md; `"unverified"` candidates can only be run with an explicit
override flag. Models whose license was verified as non-commercial are not listed
here at all (see the "Rejected" table in LICENSES.md); bench/tests/test_candidates.py
asserts that.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal

from bench.config import Lang

LicenseStatus = Literal["ok", "unverified"]
STTBackend = Literal["transformers", "faster_whisper"]
TTSBackend = Literal["navoiy", "qwen3_tts", "chatterbox", "piper"]


class LicenseError(RuntimeError):
    """Raised when a candidate is run without a verified commercial-use license."""


@dataclass(frozen=True)
class STTCandidate:
    id: str
    hf_id: str
    backends: tuple[STTBackend, ...]
    langs: tuple[Lang, ...]
    license: str
    license_status: LicenseStatus
    notes: str = ""
    # Passed to the backend: e.g. faster-whisper model name, forced language behaviour.
    params: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))

    @property
    def default_backend(self) -> STTBackend:
        return self.backends[0]


@dataclass(frozen=True)
class TTSCandidate:
    id: str
    hf_id: str
    backend: TTSBackend
    langs: tuple[Lang, ...]
    license: str
    license_status: LicenseStatus
    streaming: bool
    notes: str = ""
    params: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))


STT_CANDIDATES: tuple[STTCandidate, ...] = (
    STTCandidate(
        id="rubaistt_v2_medium",
        hf_id="islomov/rubaistt_v2_medium",
        backends=("transformers", "faster_whisper"),
        langs=("uz", "ru"),
        license="Apache-2.0",
        license_status="ok",
        notes="Whisper-medium Uzbek fine-tune, Tashkent-dialect data. Primary uz candidate. "
        "Run on ru too: if it degrades Russian, the turbo fallback is needed.",
        params=MappingProxyType({"force_language": True}),
    ),
    STTCandidate(
        id="ovozify_whisper_small_uz",
        hf_id="OvozifyLabs/whisper-small-uz-v1",
        backends=("transformers", "faster_whisper"),
        langs=("uz", "ru"),
        license="Apache-2.0",
        license_status="ok",
        notes="Whisper-small trained for uz+ru+en mixed speech. Candidate for code-mixed calls.",
        params=MappingProxyType({"force_language": False}),
    ),
    STTCandidate(
        id="whisper_large_v3_turbo",
        hf_id="openai/whisper-large-v3-turbo",
        backends=("faster_whisper", "transformers"),
        langs=("uz", "ru"),
        license="MIT",
        license_status="ok",
        notes="Russian fallback, selected by language ID only if the Uzbek fine-tune "
        "degrades Russian.",
        params=MappingProxyType({"force_language": True, "faster_whisper_model": "large-v3-turbo"}),
    ),
)

TTS_CANDIDATES: tuple[TTSCandidate, ...] = (
    TTSCandidate(
        id="navoiy",
        hf_id="aisha-org/navoiy-tts",
        backend="navoiy",
        langs=("uz",),
        license="Apache-2.0 (checkpoint), Apache-2.0 (CosyVoice2-0.5B base and runtime)",
        license_status="ok",
        streaming=True,
        notes="CosyVoice2-0.5B LLM fine-tune. Needs the CosyVoice checkout, the base model, "
        "the emotion_600h_joint.pt checkpoint and a CONSENTED reference-speaker WAV "
        "(voice cloning). Ships a uz number/date normaliser (uztts.normalize).",
        params=MappingProxyType({"emotion": "calm", "sample_rate": 24_000}),
    ),
    TTSCandidate(
        id="sayro_1_7b",
        hf_id="uzlm/sayro-tts-1.7B",
        backend="qwen3_tts",
        langs=("uz",),
        license="other: sayro-terms-of-use (gated, manual approval)",
        license_status="unverified",
        streaming=False,
        notes="Qwen3-TTS-12Hz-1.7B fine-tune for Uzbek. Commercial terms live at "
        "sayro.uz/terms which was unreachable on 2026-09-17. Do not run without "
        "--allow-unverified and do not ship until the owner has the terms in writing.",
        params=MappingProxyType({"speaker": None, "language": "Uzbek"}),
    ),
    TTSCandidate(
        id="qwen3_tts_1_7b",
        hf_id="Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
        backend="qwen3_tts",
        langs=("ru",),
        license="Apache-2.0",
        license_status="ok",
        streaming=True,
        notes="Russian is one of its ten supported languages; Uzbek is not. Streaming "
        "generation is advertised; the adapter measures total time until the streaming "
        "API is confirmed on the box.",
        params=MappingProxyType({"speaker": "Ryan", "language": "Russian"}),
    ),
    TTSCandidate(
        id="chatterbox_multilingual",
        hf_id="ResembleAI/chatterbox",
        backend="chatterbox",
        langs=("ru",),
        license="MIT",
        license_status="ok",
        streaming=False,
        notes="23 languages incl. Russian. Non-streaming: time-to-first-audio == total time.",
        params=MappingProxyType({"language_id": "ru"}),
    ),
    TTSCandidate(
        id="piper_ru_denis",
        hf_id="rhasspy/piper-voices",
        backend="piper",
        langs=("ru",),
        license="MIT (piper runtime) / CC0 (ru_RU-denis-medium voice)",
        license_status="ok",
        streaming=True,
        notes="Guaranteed fallback: fast on CPU, lower naturalness.",
        params=MappingProxyType({"voice": "ru_RU-denis-medium"}),
    ),
    TTSCandidate(
        id="piper_ru_dmitri",
        hf_id="rhasspy/piper-voices",
        backend="piper",
        langs=("ru",),
        license="MIT (piper runtime) / CC0 (ru_RU-dmitri-medium voice)",
        license_status="ok",
        streaming=True,
        notes="Second CC0 Russian Piper voice. irina (license unknown) and ruslan "
        "(CC-BY-NC-SA) are excluded.",
        params=MappingProxyType({"voice": "ru_RU-dmitri-medium"}),
    ),
)


def get_stt(candidate_id: str) -> STTCandidate:
    for c in STT_CANDIDATES:
        if c.id == candidate_id:
            return c
    raise KeyError(
        f"unknown STT candidate {candidate_id!r}; known: {[c.id for c in STT_CANDIDATES]}"
    )


def get_tts(candidate_id: str) -> TTSCandidate:
    for c in TTS_CANDIDATES:
        if c.id == candidate_id:
            return c
    raise KeyError(
        f"unknown TTS candidate {candidate_id!r}; known: {[c.id for c in TTS_CANDIDATES]}"
    )


def assert_runnable(candidate: STTCandidate | TTSCandidate, allow_unverified: bool = False) -> None:
    if candidate.license_status == "ok":
        return
    if allow_unverified:
        return
    raise LicenseError(
        f"{candidate.id} ({candidate.hf_id}) has license status "
        f"{candidate.license_status!r}: {candidate.license}. Verify it in bench/LICENSES.md "
        "or pass --allow-unverified for a local experiment only."
    )
