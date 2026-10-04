"""The dialogue controller — CLAUDE.md section 6 state machine, pure Python.

    GREETING → LISTEN → INTAKE → RULES → QA → CLOSE

The LLM only classifies intent, extracts intake facts and rephrases an approved KB
answer. Routing comes from agent.rules; hard-stops and the question budget are
enforced here; every spoken answer carries the KB entry it came from.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

from agent.config import AgentConfig
from agent.intake.rule_extract import answered_unknown, hard_stop_scan, rule_extract
from agent.intake.schema import IntakeFacts, merge, reconcile
from agent.kb import KBHit, KBSearch
from agent.lang import get_pack
from agent.llm import ChatBackend, LLMError, structured
from agent.llm.prompts import IntentOut, extract_prompt, intent_prompt
from agent.rephrase import rephrase
from agent.rules import hard_stops
from agent.rules.routing import Decision, RoutingTable, Rule, load_table, missing_facts, route

log = logging.getLogger(__name__)

STATES = ("GREETING", "LISTEN", "INTAKE", "RULES", "QA", "CLOSE")
OUTCOME_OF_VERDICT = {
    "ROUTE_ANDROLOGIST": "route_andrologist",
    "ROUTE_REPRODUCTOLOGIST": "route_reproductologist",
    "RECOMMEND_PRODUCT": "recommend_product",
    "ROUTE_DOCTOR_AND_PRODUCT": "route_doctor_and_product",
    "ESCALATE_HUMAN": "escalate_human",
}
NO_GUARANTEE_KB = 9  # rule 8: every RECOMMEND_PRODUCT close includes Q9


@dataclass(frozen=True)
class Escalation:
    # hard_stop | request_human | low_confidence | off_topic_limit | intake_incomplete | other
    reason: str
    notes: str = ""


@dataclass(frozen=True)
class TurnRecord:
    idx: int
    speaker: str  # caller | agent
    text: str
    state: str
    intent: str | None = None
    kb_number: int | None = None
    kb_entry_id: int | None = None
    retrieval_score: float | None = None
    escalation_reason: str | None = None
    latency_ms: int | None = None


@dataclass
class Clarification:
    query: str
    candidates: list[KBHit]
    rounds: int = 1


@dataclass
class Session:
    lang: str
    state: str = "GREETING"
    facts: IntakeFacts = field(default_factory=IntakeFacts)
    asked: list[str] = field(default_factory=list)
    asked_unknown: set[str] = field(default_factory=set)
    pending: str | None = None
    off_topic_streak: int = 0
    clarification: Clarification | None = None
    clarifications_used: int = 0
    verdict: Decision | None = None
    hard_stopped: bool = False
    escalation: Escalation | None = None
    awaiting_callback: bool = False
    callback_phone: str | None = None
    closed: bool = False
    answers_given: int = 0
    turns: list[TurnRecord] = field(default_factory=list)

    @property
    def questions_asked(self) -> int:
        return len(self.asked)

    @property
    def outcome(self) -> str:
        if self.verdict is not None:
            return OUTCOME_OF_VERDICT[self.verdict.verdict]
        if self.escalation is not None and self.escalation.reason == "low_confidence":
            return "escalate_qa"
        return "escalate_human"

    @property
    def pending_question_label(self) -> str:
        return f"[{self.pending}]" if self.pending else ""


class TurnSink:
    """Where turns and the final outcome go (the CRM in production, memory in tests).
    `stages` and `recording` are filled by the voice pipeline (Phase 2a); text sessions
    leave them empty."""

    def on_turn(  # pragma: no cover - interface
        self, session: Session, turn: TurnRecord, stages: dict[str, int] | None = None
    ) -> None:
        pass

    def on_close(  # pragma: no cover - interface
        self, session: Session, recording: str | None = None
    ) -> None:
        pass


class DialogueController:
    def __init__(
        self,
        *,
        lang: str,
        llm: ChatBackend,
        kb: KBSearch,
        phrases,
        config: AgentConfig | None = None,
        table: RoutingTable | None = None,
        sink: TurnSink | None = None,
        rephrase_with_llm: bool = False,
    ):
        self.lang = lang
        self.llm = llm
        self.kb = kb
        self.phrases = phrases
        self.config = config or AgentConfig(lang=lang)
        self.table = table or load_table()
        self.sink = sink or TurnSink()
        self.rephrase_with_llm = rephrase_with_llm
        self.lexicon = get_pack(lang).lexicon
        self.session = Session(lang=lang)
        self._callback_phrases = None  # set when the callback is captured in another language

    # ------------------------------------------------------------------ recording
    def _record(self, speaker: str, text: str, **kw) -> TurnRecord:
        s = self.session
        turn = TurnRecord(idx=len(s.turns), speaker=speaker, text=text, state=s.state, **kw)
        s.turns.append(turn)
        self.sink.on_turn(s, turn)
        return turn

    def _say(
        self,
        text: str,
        *,
        intent: str | None = None,
        hit: KBHit | None = None,
        escalation_reason: str | None = None,
        started: float | None = None,
    ) -> TurnRecord:
        latency = int((time.perf_counter() - started) * 1000) if started else None
        return self._record(
            "agent",
            text,
            intent=intent,
            kb_number=hit.number if hit else None,
            kb_entry_id=hit.entry_id if hit else None,
            retrieval_score=hit.score if hit else None,
            escalation_reason=escalation_reason,
            latency_ms=latency,
        )

    def _close(self) -> None:
        s = self.session
        s.state = "CLOSE"
        s.closed = True
        self.sink.on_close(s)

    # ------------------------------------------------------------------ KB helpers
    def _spoken(self, hit: KBHit) -> str:
        result = rephrase(hit, self.lang, self.llm if self.rephrase_with_llm else None)
        if result.rejected_reason:
            log.info("rephrase of Q%s rejected: %s", hit.number, result.rejected_reason)
        return result.text

    def _entry(self, number: int) -> KBHit | None:
        hit = self.kb.get(number, self.lang)
        if hit is None or not hit.speakable:
            log.warning("KB entry Q%s is not speakable (missing, inactive or needs_review)", number)
            return None
        return hit

    def _speak_answer(self, hit: KBHit, intent: str, started: float) -> None:
        """A KB answer to a caller's question: short acknowledgement + the (verbatim)
        entry + the follow-up that returns to the flow, in one turn, so a verbatim
        answer never sounds clipped."""
        s = self.session
        ack = self.phrases.pick("answer_ack", s.answers_given)
        s.answers_given += 1
        text = f"{ack} {self._spoken(hit)} {self._follow_up()}"
        self._say(" ".join(text.split()), intent=intent, hit=hit, started=started)

    def _follow_up(self) -> str:
        """What comes after an answer (or an escalated question): back to the pending
        intake question, the first intake question, or "anything else?" in QA."""
        s = self.session
        if s.closed or s.awaiting_callback:
            return ""
        if s.state == "INTAKE" and s.pending:
            return f"{self.phrases.get('repeat_question')} {self.phrases.question(s.pending)}"
        if s.state == "LISTEN":
            return self._next_question_text(intro=True) or ""
        if s.state == "QA":
            return self.phrases.get("anything_else")
        return ""

    # ------------------------------------------------------------------ public API
    def start(self, phrases=None, lang: str | None = None) -> TurnRecord:
        """The opening line (AI disclosure, rule 6). A call in another language than this
        controller's (an Uzbek call while only the Russian pack exists) greets with that
        language's phrases and records the call under that language."""
        if lang:
            self.session.lang = lang
        turn = self._say((phrases or self.phrases).get("greeting"))
        self.session.state = "LISTEN"
        return turn

    def language_unavailable(self, lang: str, phrases, utterance: str = "") -> list[TurnRecord]:
        """Phase 2a stop-gap for rule 11: the caller speaks a language whose KB and models
        do not exist yet. Record what they said, say the fixed line in their language,
        escalate and capture a callback. No KB entry is spoken on this path."""
        s = self.session
        if s.closed:
            return []
        before = len(s.turns)
        if utterance:
            self._record("caller", utterance)
        s.escalation = Escalation("other", f"{lang} not yet available")
        s.awaiting_callback = True
        s.pending = None
        s.clarification = None
        self._callback_phrases = phrases
        text = f"{phrases.get('language_unavailable')} {phrases.get('callback_ask')}"
        self._say(" ".join(text.split()), escalation_reason="other")
        return s.turns[before:]

    def handle(self, utterance: str) -> list[TurnRecord]:
        s = self.session
        if s.closed:
            return []
        started = time.perf_counter()
        before = len(s.turns)
        if s.awaiting_callback:
            self._record("caller", utterance)
            self._finish_callback(utterance, started)
            return s.turns[before + 1 :]
        try:
            intent = self._classify(utterance)
        except LLMError as exc:
            self._record("caller", utterance)
            self._llm_failure(f"intent: {exc}", started)
            return s.turns[before + 1 :]
        intent = self._intent_safety_net(utterance, intent)
        self._record("caller", utterance, intent=intent)
        if intent != "off_topic":
            s.off_topic_streak = 0
        # Rule 3: listen for hard-stop terms on every turn, whatever the intent
        # ("...можно ли принимать при непроходимости труб?" is a hard-stop, not a question).
        if intent not in ("goodbye", "request_human") and not s.hard_stopped:
            s.facts = merge(s.facts, hard_stop_scan(utterance, self.lang))
            stop = hard_stops.triggered(self.table, s.facts)
            if stop is not None:
                self._hard_stop(stop.id, intent, started)
                return s.turns[before + 1 :]
        handler = {
            "request_human": self._on_request_human,
            "goodbye": self._on_goodbye,
            "off_topic": self._on_off_topic,
            "small_talk": self._on_small_talk,
            "product_question": self._on_product_question,
            "intake_answer": self._on_intake_answer,
        }[intent]
        handler(utterance, intent, started)
        return s.turns[before + 1 :]

    # ------------------------------------------------------------------ LLM calls
    def _classify(self, utterance: str) -> str:
        s = self.session
        pending_text = (
            f"{s.pending_question_label} {self.phrases.question(s.pending)}" if s.pending else ""
        )
        system, user = intent_prompt(utterance, self.lang, s.state, pending_text)
        return structured(
            self.llm,
            system=system,
            user=user,
            schema=IntentOut,
            retries=self.config.policy.llm_retries,
        ).intent

    def _extract(self, utterance: str) -> IntakeFacts:
        s = self.session
        pending_text = (
            f"{s.pending_question_label} {self.phrases.question(s.pending)}" if s.pending else ""
        )
        system, user = extract_prompt(utterance, self.lang, pending_text)
        llm_facts = structured(
            self.llm,
            system=system,
            user=user,
            schema=IntakeFacts,
            retries=self.config.policy.llm_retries,
        )
        return reconcile(llm_facts, rule_extract(utterance, self.lang, s.pending), s.pending)

    def _intent_safety_net(self, utterance: str, intent: str) -> str:
        """An unmistakable product question (question form + product vocabulary) is a
        product question even if the model called it an intake answer; the same for a
        clear request for a person. Everything else stays with the model."""
        lowered = utterance.lower()
        lx = self.lexicon
        if intent == "intake_answer":
            if lx.request_human.search(lowered):
                return "request_human"
            if lx.question_marker.search(lowered) and lx.product_terms.search(lowered):
                log.info(
                    "intent safety net: %r -> product_question (model said %s)", utterance, intent
                )
                return "product_question"
        return intent

    def _llm_failure(self, detail: str, started: float) -> None:
        s = self.session
        s.escalation = Escalation("other", f"LLM output invalid after retry ({detail[:120]})")
        s.awaiting_callback = True
        self._say(self.phrases.get("llm_failure"), escalation_reason="other", started=started)

    # ------------------------------------------------------------------ intents
    def _on_request_human(self, utterance: str, intent: str, started: float) -> None:
        s = self.session
        s.escalation = Escalation("request_human", "caller asked for a person")
        s.awaiting_callback = True
        self._say(
            self.phrases.get("request_human"),
            intent=intent,
            escalation_reason="request_human",
            started=started,
        )

    def _on_goodbye(self, utterance: str, intent: str, started: float) -> None:
        s = self.session
        if s.verdict is None and s.escalation is None:
            s.escalation = Escalation("other", "caller said goodbye before a verdict")
        self._say_goodbye(intent, started)

    def _say_goodbye(self, intent: str | None, started: float) -> None:
        s = self.session
        s.state = "CLOSE"
        if s.verdict and s.verdict.verdict == "RECOMMEND_PRODUCT":
            q9 = self._entry(NO_GUARANTEE_KB)
            if q9:
                self._say(
                    f"{self._spoken(q9)} {self.phrases.get('goodbye')}",
                    intent=intent,
                    hit=q9,
                    started=started,
                )
                self._close()
                return
        self._say(self.phrases.get("goodbye"), intent=intent, started=started)
        self._close()

    def _on_off_topic(self, utterance: str, intent: str, started: float) -> None:
        s = self.session
        s.off_topic_streak += 1
        if s.off_topic_streak >= self.config.policy.off_topic_limit:
            if s.escalation is None:
                s.escalation = Escalation("off_topic_limit", "three consecutive off-topic turns")
            s.state = "CLOSE"
            self._say(
                self.phrases.get("off_topic_close"),
                intent=intent,
                escalation_reason="off_topic_limit",
                started=started,
            )
            self._close()
            return
        self._say(
            f"{self.phrases.get('off_topic_redirect')} {self._resume_prompt()}".strip(),
            intent=intent,
            started=started,
        )

    def _on_small_talk(self, utterance: str, intent: str, started: float) -> None:
        self._say(
            f"{self.phrases.get('small_talk_ack')} {self._resume_prompt()}".strip(),
            intent=intent,
            started=started,
        )

    def _resume_prompt(self) -> str:
        s = self.session
        if s.state == "INTAKE" and s.pending:
            return f"{self.phrases.get('repeat_question')} {self.phrases.question(s.pending)}"
        if s.state == "QA":
            return self.phrases.get("anything_else")
        return ""

    # ------------------------------------------------------------------ QA
    def _on_product_question(self, utterance: str, intent: str, started: float) -> None:
        s = self.session
        if s.hard_stopped:
            self._say(self.phrases.get("after_hard_stop"), intent=intent, started=started)
            return
        if s.clarification is not None:
            self._resolve_clarification(utterance, intent, started)
            return
        self._answer(utterance, intent, started)

    def _answer(self, query: str, intent: str, started: float) -> None:
        s = self.session
        th = self.config.retrieval
        hits = [h for h in self.kb.search(query, self.lang, th.top_k) if h.speakable]
        top = hits[0] if hits else None
        if top and top.score >= th.answer:
            s.clarification = None
            self._speak_answer(top, intent, started)
            return
        if (
            top
            and top.score >= th.clarify
            and len(hits) >= 2
            and s.clarifications_used < th.max_clarifications
        ):
            s.clarification = Clarification(query=query, candidates=hits[:2])
            s.clarifications_used += 1
            self._say(
                self.phrases.get("clarify", a=_quote(hits[0].question), b=_quote(hits[1].question)),
                intent=intent,
                started=started,
            )
            return
        self._escalate_qa(query, intent, started)

    def _resolve_clarification(self, utterance: str, intent: str, started: float) -> None:
        s = self.session
        clar = s.clarification
        assert clar is not None
        lx = self.lexicon
        pick = None
        if lx.clarify_pick_first.search(utterance.lower()):
            pick = clar.candidates[0]
        elif lx.clarify_pick_second.search(utterance.lower()):
            pick = clar.candidates[1]
        if pick is None:
            th = self.config.retrieval
            hits = [
                h
                for h in self.kb.search(f"{clar.query} {utterance}", self.lang, th.top_k)
                if h.speakable
            ]
            if hits and hits[0].score >= th.answer:
                pick = hits[0]
            elif (
                hits
                and hits[0].score >= th.clarify
                and s.clarifications_used < th.max_clarifications
            ):
                s.clarification = Clarification(
                    query=f"{clar.query} {utterance}", candidates=hits[:2], rounds=clar.rounds + 1
                )
                s.clarifications_used += 1
                self._say(
                    self.phrases.get(
                        "clarify", a=_quote(hits[0].question), b=_quote(hits[1].question)
                    ),
                    intent=intent,
                    started=started,
                )
                return
        s.clarification = None
        if pick is None:
            self._escalate_qa(clar.query, intent, started)
        else:
            self._speak_answer(pick, intent, started)

    def _escalate_qa(self, query: str, intent: str, started: float) -> None:
        s = self.session
        if s.escalation is None:
            s.escalation = Escalation("low_confidence", f"unanswered question: {query[:200]}")
        s.clarification = None
        text = f"{self.phrases.get('escalate_qa')} {self._follow_up()}"
        self._say(
            " ".join(text.split()),
            intent=intent,
            escalation_reason="low_confidence",
            started=started,
        )

    # ------------------------------------------------------------------ intake
    def _on_intake_answer(self, utterance: str, intent: str, started: float) -> None:
        s = self.session
        if s.clarification is not None:
            if len(utterance.split()) <= 5:
                self._resolve_clarification(utterance, intent, started)
                return
            s.clarification = None  # the caller moved on; the question stays unanswered
        if s.state == "QA":
            if self.lexicon.no.search(utterance.strip().lower()):
                self._say_goodbye(intent, started)
            else:
                self._say(self.phrases.get("anything_else"), intent=intent, started=started)
            return
        try:
            facts = self._extract(utterance)
        except LLMError as exc:
            self._llm_failure(f"extract: {exc}", started)
            return
        s.facts = merge(s.facts, facts)
        if s.pending and not s.facts.known(s.pending) and answered_unknown(utterance, self.lang):
            s.asked_unknown.add(s.pending)
        s.state = "INTAKE"
        self._route_or_ask(intent, started)

    def _route_or_ask(self, intent: str, started: float) -> None:
        s = self.session
        stop = hard_stops.triggered(self.table, s.facts)
        if stop is not None:
            self._hard_stop(stop.id, intent, started)
            return
        next_key = self._next_question_key()
        decision = route(
            self.table,
            s.facts,
            hard_stop_id=None,
            questions_asked=s.questions_asked,
            nothing_left_to_ask=next_key is None,
        )
        if decision is not None:
            self._speak_verdict(decision, intent, started)
            return
        if next_key is None:  # nothing left to ask and no rule fires: the table cannot decide
            rule = self._rule("intake_incomplete")
            self._speak_verdict(Decision(rule.verdict, rule.id, rule.kb), intent, started)
            return
        self._ask_next(intro=s.questions_asked == 0, intent=intent, started=started)

    def _rule(self, rule_id: str) -> Rule:
        return next(r for r in self.table.rules if r.id == rule_id)

    def _next_question_key(self) -> str | None:
        s = self.session
        for key in missing_facts(self.table, s.facts):
            if key not in s.asked_unknown:
                return key
        return None

    def _next_question_text(self, *, intro: bool = False) -> str | None:
        """Move the intake to the next missing fact and return the question to speak."""
        s = self.session
        key = self._next_question_key()
        if key is None:
            return None
        s.pending = key
        s.asked.append(key)
        s.state = "INTAKE"
        text = self.phrases.question(key)
        return f"{self.phrases.get('intake_intro')} {text}" if intro else text

    def _ask_next(
        self, *, intro: bool = False, intent: str | None = None, started: float | None = None
    ) -> None:
        text = self._next_question_text(intro=intro)
        if text is not None:
            self._say(text, intent=intent, started=started)

    # ------------------------------------------------------------------ verdicts
    def _speak_verdict(self, decision: Decision, intent: str | None, started: float | None) -> None:
        s = self.session
        s.verdict = decision
        s.pending = None
        s.state = "RULES"
        if decision.verdict == "ESCALATE_HUMAN":
            reason = "intake_incomplete" if decision.rule_id == "intake_incomplete" else "hard_stop"
            notes = f"rule {decision.rule_id}" + (
                f", hard-stop {decision.hard_stop_id} -> {decision.specialist_hint}"
                if decision.hard_stop_id
                else ""
            )
            s.escalation = Escalation(reason, notes)
            s.hard_stopped = decision.hard_stop_id is not None
            s.awaiting_callback = True
            # The specialist line: Q77 (andrologist) / Q78 (reproductologist) / Q43 (none),
            # chosen by the hard-stop's specialist_hint in routing.yaml.
            line = self._entry(decision.kb[0]) if decision.kb else None
            spoken = self._spoken(line) if line else ""
            intro = self.phrases.specialist_intro(decision.specialist_hint)
            text = f"{intro} {spoken} {self.phrases.get('callback_ask')}"
            self._say(
                " ".join(text.split()),
                intent=intent,
                hit=line,
                escalation_reason=reason,
                started=started,
            )
            return
        entry = self._entry(decision.kb[0]) if decision.kb else None
        body = self._spoken(entry) if entry else ""
        text = (
            f"{self.phrases.verdict_intro(decision.verdict)} {body} {self.phrases.get('qa_invite')}"
        )
        self._say(" ".join(text.split()), intent=intent, hit=entry, started=started)
        s.state = "QA"

    def _hard_stop(self, stop_id: str, intent: str, started: float) -> None:
        s = self.session
        decision = route(
            self.table, s.facts, hard_stop_id=stop_id, questions_asked=s.questions_asked
        )
        assert decision is not None and decision.hard_stop_id == stop_id  # priority 1
        self._speak_verdict(decision, intent, started)

    # ------------------------------------------------------------------ callback
    def _finish_callback(self, utterance: str, started: float) -> None:
        s = self.session
        m = self.lexicon.phone_number.search(utterance)
        s.callback_phone = (
            "".join(ch for ch in m.group(1) if ch.isdigit() or ch == "+")
            if m
            else self.config.caller_number
        )
        s.awaiting_callback = False
        s.state = "CLOSE"
        phrases = self._callback_phrases or self.phrases
        self._say(phrases.get("callback_confirm"), started=started)
        self._close()


def _quote(question: str) -> str:
    q = question.strip().rstrip("?").strip()
    return f"«{q}»"
