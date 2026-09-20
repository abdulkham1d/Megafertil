"""Generate the plumbing fixtures: Russian caller lines synthesised with Piper.

PLUMBING FIXTURES ONLY — see README.md in this folder. Never a benchmark input.

    uv run python agent/voice/fixtures/make_fixtures.py
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from agent.voice.audio import read_wav, resample, write_wav  # noqa: E402
from agent.voice.config import IN_SAMPLE_RATE, TTSConfig  # noqa: E402

# The p01 persona (agent/tests/personas/p01_pregravid_product.yaml) plus a product
# question and an interruption line. Numbers as words: Piper reads digits poorly in ru.
LINES: dict[str, str] = {
    # Each line states the fact twice where whisper-small tends to mishear Piper
    # ("мы с мужем" -> "мы сможем"), so the deterministic extractor still gets it.
    "plumbing_ru_01_opening": (
        "Здравствуйте. Мы с мужем планируем ребёнка вдвоём, уже восемь месяцев, "
        "и ничего не получается."
    ),
    "plumbing_ru_02_ages": "Мне тридцать два года, а мужу тридцать пять лет.",
    "plumbing_ru_03_pregnancies": "Нет, беременностей не было.",
    "plumbing_ru_04_diagnoses": "Нет, диагнозов не ставили, всё в норме.",
    "plumbing_ru_05_tests": "Анализы сдавали: спермограмма и УЗИ, всё в норме.",
    "plumbing_ru_06_care": "Нет, не наблюдаемся и ничего не принимаем.",
    "plumbing_ru_07_ivf": "Нет, ЭКО не планируем.",
    "plumbing_ru_08_question": "Скажите, как правильно хранить препарат?",
    "plumbing_ru_09_bye": "Спасибо, всё понятно, до свидания.",
    "plumbing_ru_10_interrupt": "Подождите, у меня вопрос.",
    "plumbing_ru_11_no": "Нет.",
}


def check() -> None:
    """Transcribe every fixture with the pipeline's STT and show what the extractor gets
    out of it — the way to validate a wording change before running the session."""
    from faster_whisper import WhisperModel

    from agent.intake.rule_extract import rule_extract
    from agent.voice.config import STTConfig
    from agent.voice.stt import pcm_to_float

    config = STTConfig()
    model = WhisperModel(
        config.model,
        device="cpu",
        compute_type=config.compute_type,
        download_root=str(config.download_dir),
    )
    for stem in LINES:
        path = HERE / f"{stem}.wav"
        pcm, _rate, _ch = read_wav(path)
        segments, _info = model.transcribe(
            pcm_to_float(pcm), language="ru", beam_size=1, initial_prompt=config.domain_prompt
        )
        text = " ".join(seg.text.strip() for seg in segments).strip()
        facts = rule_extract(text, "ru").model_dump(exclude_none=True)
        print(f"{stem}")
        print(f"  heard: {text}")
        print(f"  facts: {facts}")


def main() -> None:
    from piper import PiperVoice
    from piper.download_voices import download_voice

    config = TTSConfig()
    config.download_dir.mkdir(parents=True, exist_ok=True)
    model = config.download_dir / f"{config.voice}.onnx"
    if not model.exists():
        print(f"downloading Piper voice {config.voice} into {config.download_dir}")
        download_voice(config.voice, config.download_dir)
    voice = PiperVoice.load(model)
    for stem, text in LINES.items():
        pcm = b"".join(chunk.audio_int16_bytes for chunk in voice.synthesize(text))
        pcm16k = resample(pcm, voice.config.sample_rate, IN_SAMPLE_RATE)
        write_wav(HERE / f"{stem}.wav", pcm16k, IN_SAMPLE_RATE)
        print(f"{stem}.wav  {len(pcm16k) / (2 * IN_SAMPLE_RATE):.2f}s  {text}")


if __name__ == "__main__":
    if "--check" in sys.argv:
        check()
    else:
        main()
