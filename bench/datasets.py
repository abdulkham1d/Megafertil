"""Typed loaders for the benchmark input files (bench/data/*.yaml)."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from bench.config import PHRASES_PATH, TTS_ANSWERS_PATH, Lang


class Phrase(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(pattern=r"^(uz|ru)_\d{2}$")
    lang: Lang
    text: str = Field(min_length=1)
    domain_terms: tuple[str, ...] = ()
    mixed: bool = False

    @field_validator("text")
    @classmethod
    def _no_digits(cls, v: str) -> str:
        if any(ch.isdigit() for ch in v):
            raise ValueError("reference transcripts must spell numbers in words")
        return v


class PhraseSet(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    version: int
    phrases: tuple[Phrase, ...]
    required_terms: dict[Lang, tuple[str, ...]]

    @field_validator("phrases")
    @classmethod
    def _unique_ids(cls, v: tuple[Phrase, ...]) -> tuple[Phrase, ...]:
        ids = [p.id for p in v]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate phrase ids")
        return v

    def by_lang(self, lang: Lang) -> tuple[Phrase, ...]:
        return tuple(p for p in self.phrases if p.lang == lang)


class TTSAnswer(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(pattern=r"^kb_\d{3}$")
    kb_number: int = Field(ge=1, le=624)
    topic: str
    ru: str = Field(min_length=1)
    ru_spoken: str = Field(min_length=1)
    uz_spoken: str = Field(min_length=1)

    def text_for(self, lang: Lang, raw: bool = False) -> str:
        if lang == "ru":
            return self.ru if raw else self.ru_spoken
        return self.uz_spoken


class TTSAnswerSet(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    version: int
    answers: tuple[TTSAnswer, ...]

    @field_validator("answers")
    @classmethod
    def _unique(cls, v: tuple[TTSAnswer, ...]) -> tuple[TTSAnswer, ...]:
        ids = [a.id for a in v]
        nums = [a.kb_number for a in v]
        if len(ids) != len(set(ids)) or len(nums) != len(set(nums)):
            raise ValueError("duplicate answer ids or kb numbers")
        return v


def _load_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: top level must be a mapping")
    return data


def load_phrases(path: Path = PHRASES_PATH) -> PhraseSet:
    return PhraseSet.model_validate(_load_yaml(path))


def load_tts_answers(path: Path = TTS_ANSWERS_PATH) -> TTSAnswerSet:
    return TTSAnswerSet.model_validate(_load_yaml(path))
