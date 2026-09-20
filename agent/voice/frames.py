"""Custom control frames: agent-turn boundaries.

Pipecat reports `BotStartedSpeakingFrame` / `BotStoppedSpeakingFrame` per TTS context —
per sentence here, since the dialogue pushes one sentence at a time. The transports
(and the caller script) need the boundaries of the whole agent turn, which only the
dialogue processor knows (it owns the sentence ledger). Both frames travel upstream from
the dialogue processor to the input transport.
"""

from __future__ import annotations

from dataclasses import dataclass

from pipecat.frames.frames import SystemFrame


@dataclass
class AgentTurnStartedFrame(SystemFrame):
    turn_idx: int = -1


@dataclass
class AgentTurnEndedFrame(SystemFrame):
    turn_idx: int = -1
