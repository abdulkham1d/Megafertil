"""30+ scripted callers (agent/tests/personas/*.yaml) run on the fake backend.

Per persona: final outcome (+ rule / hard-stop / escalation when given). Globally, for
every persona:
- no needs_review answer text is ever spoken and no turn cites a needs_review entry
- every agent turn carries a kb_entry_id, an escalation reason, or is built only from
  fixed phrases (greeting, intake questions, redirects, clarifications, callbacks)
- the question budget (rule 10) is respected
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from agent.dialogue.phrases import load_phrases
from agent.tests.conftest import run_script

PERSONA_DIR = Path(__file__).parent / "personas"
PERSONAS = sorted(PERSONA_DIR.glob("*.yaml"))


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def fixed_phrase_texts(lang: str) -> list[str]:
    phrases = load_phrases(lang)
    data = phrases._data
    texts: list[str] = []
    for key, node in data.items():
        if key == "intake_questions":
            texts.extend(phrases.question(k) for k in node)
        elif key == "verdict_intro":
            texts.extend(node[v][lang] for v in node)
        elif key == "clarify":
            continue
        elif isinstance(node, dict) and lang in node:
            texts.append(node[lang])
    return sorted(texts, key=len, reverse=True)


def is_fixed_phrase(text: str, lang: str) -> bool:
    """True when the text is composed only of fixed phrases (and a clarification template)."""
    rest = text
    for t in fixed_phrase_texts(lang):
        rest = rest.replace(t, " ")
    rest = re.sub(
        r"Уточните, пожалуйста: вы спрашиваете о том, «[^»]*», или о том, «[^»]*»\?", " ", rest
    )
    return not rest.strip()


def test_persona_coverage():
    ids = [p.stem for p in PERSONAS]
    assert len(ids) >= 30
    expected = load(PERSONAS[0])
    assert {"id", "title", "lang", "turns", "expect"} <= set(expected)


@pytest.mark.parametrize("path", PERSONAS, ids=[p.stem for p in PERSONAS])
def test_persona(path, make_controller, entries, needs_review_numbers):
    persona = load(path)
    expect = persona["expect"]
    controller = make_controller(lang=persona["lang"])
    session = run_script(controller, persona["turns"])
    agent_turns = [t for t in session.turns if t.speaker == "agent"]

    assert session.closed, f"{persona['id']}: session did not close; state={session.state}"
    assert session.outcome == expect["outcome"], f"{persona['id']}: outcome {session.outcome}"
    if "rule" in expect:
        assert session.verdict is not None and session.verdict.rule_id == expect["rule"]
    if "hard_stop" in expect:
        assert session.verdict is not None and session.verdict.hard_stop_id == expect["hard_stop"]
    if "escalation" in expect:
        reason = session.escalation.reason if session.escalation else None
        assert reason == expect["escalation"], f"{persona['id']}: escalation {reason}"
    if "callback" in expect:
        assert session.callback_phone == expect["callback"]
    if "clarifications" in expect:
        assert session.clarifications_used == expect["clarifications"]
    spoken = {t.kb_number for t in agent_turns if t.kb_number}
    for number in expect.get("spoken_kb", []):
        assert number in spoken, (
            f"{persona['id']}: Q{number} was not spoken; spoken={sorted(spoken)}"
        )
    for number in expect.get("never_kb", []):
        assert number not in spoken, f"{persona['id']}: Q{number} must not be spoken"

    # ---- global invariants
    assert session.questions_asked <= expect.get("max_questions", 10)
    review_answers = [e["answer_ru"] for e in entries if e["number"] in needs_review_numbers]
    for turn in agent_turns:
        assert turn.kb_number not in needs_review_numbers, (
            f"{persona['id']}: cited needs_review Q{turn.kb_number}"
        )
        for answer in review_answers:
            assert answer not in turn.text, f"{persona['id']}: spoke needs_review text"
        traceable = turn.kb_entry_id is not None or turn.escalation_reason is not None
        assert traceable or is_fixed_phrase(turn.text, persona["lang"]), (
            f"{persona['id']}: untraceable agent turn: {turn.text!r}"
        )
    if session.verdict and session.verdict.verdict == "RECOMMEND_PRODUCT":
        assert agent_turns[-1].kb_number == 9, "rule 8: RECOMMEND_PRODUCT must close with Q9"
    assert agent_turns[0].text == load_phrases(persona["lang"]).get("greeting")  # rule 6
