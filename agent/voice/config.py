"""Voice pipeline configuration (Phase 2a, CPU). Model choices are documented in
docs/DECISIONS.md and bench/LICENSES.md; sizes are configurable so the GPU box (2b)
changes only these values."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from agent.config import REPO_ROOT, env

MODELS_DIR = REPO_ROOT / "models"
FIXTURES_DIR = REPO_ROOT / "agent" / "voice" / "fixtures"

SUPPORTED_LANGS = ("ru", "uz")
IN_SAMPLE_RATE = 16000  # Silero and Whisper native rate
PIPER_SAMPLE_RATE = 22050  # ru_RU-*-medium voices


@dataclass(frozen=True)
class STTConfig:
    # faster-whisper on CPU, int8; "small" is the 2a default (~460 MB, MIT)
    model: str = field(default_factory=lambda: env("VOICE_STT_MODEL", "small"))
    device: str = "cpu"
    compute_type: str = "int8"
    download_dir: Path = MODELS_DIR / "whisper"
    # language ID per utterance, restricted to the languages the agent serves
    languages: tuple[str, ...] = SUPPORTED_LANGS
    # an utterance switches the session language only when the STT is this sure
    switch_threshold: float = 0.7
    # Domain vocabulary as Whisper's initial_prompt: biases decoding toward the terms the
    # callers use (CLAUDE.md Phase 0 list). Measured on the plumbing fixtures: fixes
    # "спермограмма, УЗИ" and "диагнозов" at ~0.1 s cost (docs/DECISIONS.md).
    domain_prompt: str = (
        "Консультация по планированию беременности: Мега Фертил, спермограмма, УЗИ, "
        "гормоны, ФСГ, ЛГ, АМГ, ЭКО, ИКСИ, диагноз, варикоцеле, эндометриоз, "
        "непроходимость труб, азооспермия, Quatrefolic, гомоцистеин, капсулы, упаковка, курс."
    )
    # streaming partials: transcribe the audio so far every N seconds of speech
    # (0 disables). CPU-only plumbing: partials are shown, the controller acts on finals.
    partial_interval_s: float = field(
        default_factory=lambda: float(env("VOICE_STT_PARTIAL_S", "3.0"))
    )
    trailing_silence_secs: float = 0.3


@dataclass(frozen=True)
class TTSConfig:
    # Piper CC0 Russian voice: ru_RU-denis-medium or ru_RU-dmitri-medium
    voice: str = field(default_factory=lambda: env("VOICE_TTS_VOICE", "ru_RU-denis-medium"))
    download_dir: Path = MODELS_DIR / "piper"
    sample_rate: int = PIPER_SAMPLE_RATE


@dataclass(frozen=True)
class VADConfig:
    # Silero (bundled with Pipecat). start_secs bounds the barge-in reaction time:
    # speech must last this long before it counts, so keep it well under 300 ms.
    confidence: float = 0.6
    start_secs: float = 0.15
    stop_secs: float = 0.6
    # Pipecat's loudness gate (BS.1770 over a 400 ms window, smoothed) lags speech
    # onset; at its default 0.6 the VAD confirms speech ~300 ms after onset, at 0.3
    # ~200 ms (measured on the plumbing fixtures — docs/DECISIONS.md), which leaves
    # room inside the 300 ms barge-in budget. Room noise on a laptop mic stays far below.
    min_volume: float = 0.3
    # turn end = VAD stop + this policy floor (the caller may resume)
    user_speech_timeout_s: float = 0.4


@dataclass(frozen=True)
class VoiceConfig:
    lang: str = "ru"
    stt: STTConfig = field(default_factory=STTConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    vad: VADConfig = field(default_factory=VADConfig)
    in_sample_rate: int = IN_SAMPLE_RATE
    out_sample_rate: int = PIPER_SAMPLE_RATE
    # barge-in budget (CLAUDE.md Phase 2): caller speech must stop TTS within this
    barge_in_budget_ms: int = 300
    # recording: two-channel WAV (caller left, agent right) at this rate
    recording_sample_rate: int = IN_SAMPLE_RATE
    recordings_dir: Path = REPO_ROOT / "recordings"
    # stop a session that produces no caller speech for this long (safety net)
    idle_timeout_s: float = 120.0
