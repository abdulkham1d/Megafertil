"""Turn sink that mirrors a session into the CRM as a Call (CLAUDE.md rule 9): start on
greeting, one POST per turn, finish with outcome/intake/escalation and — for voice
sessions — the two-channel recording and per-stage latencies. `MemorySink` keeps
everything in memory for tests."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from agent.config import AgentConfig
from agent.dialogue.controller import Session, TurnRecord, TurnSink

log = logging.getLogger(__name__)


@dataclass
class MemorySink(TurnSink):
    turns: list[TurnRecord] = field(default_factory=list)
    stages: dict[int, dict[str, int]] = field(default_factory=dict)
    closed: Session | None = None
    recording: str | None = None

    def on_turn(
        self, session: Session, turn: TurnRecord, stages: dict[str, int] | None = None
    ) -> None:
        self.turns.append(turn)
        if stages:
            self.stages[turn.idx] = dict(stages)

    def on_close(self, session: Session, recording: str | None = None) -> None:
        self.closed = session
        self.recording = recording


class CRMSink(TurnSink):
    def __init__(self, config: AgentConfig, client: httpx.Client | None = None):
        ep = config.endpoints
        if not ep.crm_token:
            raise ValueError("CRM_TOKEN is not set; create one with manage.py create_service_token")
        self.config = config
        self.base = ep.crm_url.rstrip("/")
        self._client = client or httpx.Client(timeout=30)
        self._headers = {"Authorization": f"Bearer {ep.crm_token}"}
        self.call_id: int | None = None

    def _post(self, path: str, **kwargs) -> httpx.Response:
        r = self._client.post(f"{self.base}{path}", headers=self._headers, **kwargs)
        r.raise_for_status()
        return r

    def start(self, lang: str) -> int:
        r = self._post(
            "/api/calls/start",
            json={
                "direction": "inbound",
                "from_number": self.config.caller_number,
                "to_number": self.config.agent_number,
                "language_detected": lang,
            },
        )
        self.call_id = int(r.json()["id"])
        log.info("CRM call #%s started", self.call_id)
        return self.call_id

    def on_turn(
        self, session: Session, turn: TurnRecord, stages: dict[str, int] | None = None
    ) -> None:
        if self.call_id is None:
            self.start(session.lang)
        body = {
            "idx": turn.idx,
            "speaker": turn.speaker,
            "text": turn.text,
            "lang": session.lang,
            "state": turn.state,
            "intent": turn.intent if turn.speaker == "caller" else None,
            "kb_entry_id": turn.kb_entry_id,
            "retrieval_score": turn.retrieval_score,
            "latency_ms": turn.latency_ms,
        }
        if stages:
            body["stages"] = {k: int(v) for k, v in stages.items()}
        self._post(f"/api/calls/{self.call_id}/turns", json=body)

    def on_close(self, session: Session, recording: str | None = None) -> None:
        if self.call_id is None:
            return
        data: dict = {
            "outcome": session.outcome,
            "final_state": session.state,
            "intake_json": json.dumps(
                session.facts.model_dump(exclude_none=True), ensure_ascii=False
            ),
            "language_detected": session.lang,
        }
        if session.escalation is not None:
            data["escalation_reason"] = session.escalation.reason
            data["escalation_notes"] = session.escalation.notes
            if session.callback_phone:
                data["escalation_callback_phone"] = session.callback_phone
        if recording and Path(recording).exists():
            with Path(recording).open("rb") as fh:
                files = {"recording": (Path(recording).name, fh, "audio/wav")}
                self._post(f"/api/calls/{self.call_id}/finish", data=data, files=files)
        else:
            self._post(f"/api/calls/{self.call_id}/finish", data=data)
        log.info("CRM call #%s finished: %s", self.call_id, session.outcome)


DEFAULT_CALL_LANGUAGE = "uz"  # owner decision 2026-10-04; the CRM's setting wins when reachable


def call_language(config: AgentConfig, phone: str, client: httpx.Client | None = None) -> str:
    """The call language, set once before the agent's first word: the CRM answers from the
    caller's lead (the site language they used), Uzbek for an unknown number. If the CRM
    cannot be asked, the call still starts, in Uzbek."""
    ep = config.endpoints
    if not ep.crm_token:
        return DEFAULT_CALL_LANGUAGE
    own = client is None
    client = client or httpx.Client(timeout=5)
    try:
        r = client.get(
            f"{ep.crm_url.rstrip('/')}/api/leads/call-language",
            params={"phone": phone},
            headers={"Authorization": f"Bearer {ep.crm_token}"},
        )
        r.raise_for_status()
        lang = r.json().get("language")
        return lang if lang in ("uz", "ru") else DEFAULT_CALL_LANGUAGE
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("call language lookup failed (%s); using %s", exc, DEFAULT_CALL_LANGUAGE)
        return DEFAULT_CALL_LANGUAGE
    finally:
        if own:
            client.close()
