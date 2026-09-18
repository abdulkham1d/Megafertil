"""Prompts and output schemas for the three LLM jobs (CLAUDE.md rule 1: intent,
intake extraction, rephrase — nothing else). Prompts are in English; the caller's
language is passed in, and the model answers with JSON only."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent.intake.schema import IntakeFacts

IntentName = Literal[
    "intake_answer", "product_question", "off_topic", "small_talk", "request_human", "goodbye"
]

LANGUAGE_NAMES = {"ru": "Russian", "uz": "Uzbek"}


class IntentOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: IntentName


class RephraseOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=1200)


INTENT_SYSTEM = """You classify one caller utterance from a phone consultation about Mega Fertil, \
a fertility nutraceutical sold by Perfect Pharma. Callers speak {language}; they may mix in \
Uzbek or Russian words. Output JSON only: {{"intent": "<one of the classes>"}}.

Classes:
- intake_answer: the caller gives facts about their situation (who is planning, ages, how long \
trying, previous pregnancies, diagnoses, tests done, doctor's care, IVF plans), including plain \
yes/no answers to the agent's question.
- product_question: a question about the product, dosage, ingredients, storage, price, ordering, \
delivery, safety, or whether it helps in some situation.
- off_topic: unrelated to fertility, the product or the consultation (weather, football, jokes).
- small_talk: greetings, thanks, acknowledgements with no content.
- request_human: the caller wants a person, an operator, a consultant, or asks to be called back.
- goodbye: the caller is ending the conversation.
"""

INTENT_USER = """Dialogue state: {state}
The agent's last question (may be empty): {pending_question}
Caller said: "{utterance}"
"""

EXTRACT_SYSTEM = """You extract factual intake data from one caller utterance in a fertility \
consultation. Callers speak {language} and may mix in other languages. Output JSON only, \
matching the schema. Use null for anything the utterance does not state. Never guess.

Field guide:
- planning: who is planning the pregnancy: "female" (woman alone), "male" (man alone), "both".
- age_female / age_male: ages in years. "мне 36, мужу 40" -> the speaker is the woman unless the \
utterance shows the speaker is the man (e.g. "моя жена", "у меня спермограмма").
- months_trying: how long they have tried without contraception, in months (convert years).
- previous_pregnancies: outcomes mentioned: birth, miscarriage, missed (замершая), abortion. \
Use [] only if the caller says there were none.
- diagnoses: from the fixed list only. varicocele grade 2 or 3 -> varicocele_grade_2_3; blocked \
tubes -> tubal_blockage; adhesions -> adhesions; severe endometriosis (stage 3-4, "тяжёлый") -> \
endometriosis_severe; PCOS -> pcos; low AMH / low ovarian reserve -> low_amh; other female \
diagnoses -> other_female; other male -> other_male. Use [] only if the caller says no diagnosis.
- amh: the AMH value if stated (number).
- sperm_quality: normal / reduced / azoospermia when a spermogram result is described.
- tests_done: spermogram, ultrasound, hormones, genetics. Use [] only if the caller says no tests.
- under_care: currently seeing a doctor or taking prescribed treatment.
- ivf_planned: planning IVF/ICSI.
- acute_pain: the caller reports acute or severe pain.
- pregnant: the caller says she is pregnant now.
- serious_disease: the caller mentions a serious or complex disease (cancer, diabetes, TB, HIV...).
"""

EXTRACT_USER = """The agent's last question (may be empty): {pending_question}
Caller said: "{utterance}"
"""

REPHRASE_SYSTEM = """You are the voice of a phone consultant for Perfect Pharma. Rephrase the \
given approved answer in natural, warm spoken {language}. Rules: keep every fact exactly as \
given; do not add numbers, percentages, promises, guarantees, medical claims or advice that are \
not in the \
source; do not remove the no-guarantee wording if it is there; short sentences; no lists, no \
markdown, no emojis; write numbers in words. Output JSON only: {{"text": "..."}}.
"""

REPHRASE_USER = """Approved answer: "{answer}"
"""


def intent_prompt(utterance: str, lang: str, state: str, pending_question: str) -> tuple[str, str]:
    return (
        INTENT_SYSTEM.format(language=LANGUAGE_NAMES.get(lang, lang)),
        INTENT_USER.format(
            state=state, pending_question=pending_question or "—", utterance=utterance
        ),
    )


def extract_prompt(utterance: str, lang: str, pending_question: str) -> tuple[str, str]:
    return (
        EXTRACT_SYSTEM.format(language=LANGUAGE_NAMES.get(lang, lang)),
        EXTRACT_USER.format(pending_question=pending_question or "—", utterance=utterance),
    )


def rephrase_prompt(answer: str, lang: str) -> tuple[str, str]:
    return (
        REPHRASE_SYSTEM.format(language=LANGUAGE_NAMES.get(lang, lang)),
        REPHRASE_USER.format(answer=answer),
    )


__all__ = [
    "IntakeFacts",
    "IntentName",
    "IntentOut",
    "RephraseOut",
    "extract_prompt",
    "intent_prompt",
    "rephrase_prompt",
]
