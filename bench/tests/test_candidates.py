from __future__ import annotations

import pytest

from bench.candidates import (
    STT_CANDIDATES,
    TTS_CANDIDATES,
    LicenseError,
    assert_runnable,
    get_stt,
    get_tts,
)
from bench.config import LICENSES_PATH

REJECTED_HF_IDS = (
    "coqui/XTTS-v2",
    "fishaudio/fish-speech-1.5",
    "SWivid/F5-TTS",
    "facebook/mms-tts-uzb-script_cyrillic",
    "facebook/mms-tts-uzb-script_latin",
    "facebook/mms-tts-rus",
    "Saidakmal02/Uzbek_TTS",
)
REJECTED_PIPER_VOICES = ("ru_RU-irina-medium", "ru_RU-ruslan-medium")


def test_ids_unique() -> None:
    ids = [c.id for c in STT_CANDIDATES] + [c.id for c in TTS_CANDIDATES]
    assert len(ids) == len(set(ids))


def test_every_candidate_has_a_row_in_licenses_md() -> None:
    text = LICENSES_PATH.read_text(encoding="utf-8")
    for c in (*STT_CANDIDATES, *TTS_CANDIDATES):
        assert c.hf_id in text, f"{c.hf_id} missing from LICENSES.md"
        voice = c.params.get("voice") if hasattr(c, "params") else None
        if voice:
            assert str(voice) in text, f"piper voice {voice} missing from LICENSES.md"


def test_rejected_models_are_not_registered() -> None:
    registered = {c.hf_id for c in (*STT_CANDIDATES, *TTS_CANDIDATES)}
    assert not registered & set(REJECTED_HF_IDS)
    voices = {str(c.params.get("voice")) for c in TTS_CANDIDATES if c.params.get("voice")}
    assert not voices & set(REJECTED_PIPER_VOICES)


def test_ok_candidates_have_permissive_license_strings() -> None:
    for c in (*STT_CANDIDATES, *TTS_CANDIDATES):
        if c.license_status == "ok":
            assert any(k in c.license for k in ("Apache-2.0", "MIT", "CC0")), c.id
            assert "NC" not in c.license, c.id


def test_unverified_refuses_without_override() -> None:
    sayro = get_tts("sayro_1_7b")
    assert sayro.license_status == "unverified"
    with pytest.raises(LicenseError):
        assert_runnable(sayro)
    assert_runnable(sayro, allow_unverified=True)


def test_ok_runs() -> None:
    assert_runnable(get_stt("rubaistt_v2_medium"))


def test_unknown_ids() -> None:
    with pytest.raises(KeyError):
        get_stt("nope")
    with pytest.raises(KeyError):
        get_tts("nope")


def test_languages_are_covered() -> None:
    assert any("uz" in c.langs for c in TTS_CANDIDATES if c.license_status == "ok")
    assert any("ru" in c.langs for c in TTS_CANDIDATES if c.license_status == "ok")
    for c in STT_CANDIDATES:
        assert set(c.langs) == {"uz", "ru"}
