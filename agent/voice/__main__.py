"""Run a voice session on this machine (Phase 2a, CPU, Russian).

    python -m agent.voice --backend fake --transport wav \
        --script agent/voice/fixtures/session_ru.yaml
    python -m agent.voice --backend ollama --transport local          # mic + speakers
    python -m agent.voice segment some.wav                             # VAD segments

Every agent turn prints state, kb id and score; every caller turn prints the language
ID and the VAD/STT stage latencies; barge-ins print which sentence was cut. With the
CRM configured (CRM_URL, CRM_TOKEN) the session lands in admin with the recording,
the transcript and per-stage latencies.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from loguru import logger

from agent.chat import format_turn
from agent.config import AgentConfig
from agent.dialogue.controller import TurnSink
from agent.kb import HttpKB, InMemoryKB
from agent.llm import get_backend
from agent.voice.config import VoiceConfig
from agent.voice.session import VoiceSession
from agent.voice.transports import CallerScript, make_transport


def print_event(kind: str, payload: dict) -> None:
    if kind == "partial":
        print(f"  … {payload['text']}")
    elif kind == "final":
        st = payload.get("stages") or {}
        stages = " ".join(f"{k}={v}" for k, v in st.items())
        lang, prob = payload["language"], payload["probability"]
        print(f"CALLER [{lang} {prob:.2f} {stages}] {payload['text']}")
    elif kind == "agent":
        print(format_turn(payload["turn"]))
    elif kind == "tts_first_chunk":
        print(f"  (tts first chunk {payload['ms']} ms)")
    elif kind == "interrupted":
        print(
            f"  !! barge-in after {payload['elapsed_ms']} ms, sentence {payload['sentence']} "
            f"interrupted: {payload['text']!r}"
        )
    elif kind == "language" and payload["detected"] != payload["session"]:
        print(
            f"  (language {payload['detected']} {payload['probability']:.2f}; session stays "
            f"{payload['session']})"
        )


def build_session(args: argparse.Namespace) -> VoiceSession:
    voice = VoiceConfig()
    if args.stt_model:
        from dataclasses import replace

        voice = replace(voice, stt=replace(voice.stt, model=args.stt_model))
    agent_config = AgentConfig(lang="ru")
    if args.caller_number:
        from dataclasses import replace

        agent_config = replace(agent_config, caller_number=args.caller_number)
    llm = get_backend(args.backend)

    sink: TurnSink
    if args.crm:
        from agent.crm_client import CRMSink

        sink = CRMSink(agent_config)
        kb = HttpKB(agent_config.endpoints.crm_url, agent_config.endpoints.crm_token)
    else:
        from agent.crm_client import MemorySink

        sink = MemorySink()
        kb = InMemoryKB.from_json()

    # the call language is set once, before the first word (owner decision 2026-10-04)
    if args.lang == "auto":
        from agent.crm_client import DEFAULT_CALL_LANGUAGE, call_language

        call_lang = (
            call_language(agent_config, agent_config.caller_number)
            if args.crm
            else DEFAULT_CALL_LANGUAGE
        )
    else:
        call_lang = args.lang

    if args.transport == "wav":
        script = CallerScript.load(Path(args.script)) if args.script else None
        transport = make_transport(
            "wav",
            script=script,
            out_sample_rate=voice.out_sample_rate,
            output_path=Path(args.out) if args.out else None,
            speed=args.speed,
        )
    else:
        transport = make_transport("local", out_sample_rate=voice.out_sample_rate)

    from agent.voice.stt import LocalWhisperSTT
    from agent.voice.tts import make_piper_tts

    return VoiceSession(
        transport=transport,
        stt=LocalWhisperSTT(voice.stt),
        tts=make_piper_tts(voice.tts),
        llm=llm,
        kb=kb,
        sink=sink,
        config=voice,
        agent_config=agent_config,
        record=not args.no_recording,
        on_event=print_event,
        call_lang=call_lang,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command")
    seg = sub.add_parser("segment", help="print the VAD segments of a WAV file")
    seg.add_argument("wav", type=Path)
    parser.add_argument("--backend", default="fake", choices=("fake", "ollama"))
    parser.add_argument("--transport", default="local", choices=("local", "wav"))
    parser.add_argument("--script", help="caller script YAML for the wav transport")
    parser.add_argument("--out", help="write what the agent said to this WAV (wav transport)")
    parser.add_argument("--speed", type=float, default=1.0, help="wav transport time scale")
    parser.add_argument("--stt-model", default=None, help="faster-whisper size (default small)")
    parser.add_argument("--no-crm", dest="crm", action="store_false", help="keep the session local")
    parser.add_argument("--no-recording", action="store_true")
    parser.add_argument(
        "--lang",
        default="auto",
        choices=("auto", "uz", "ru"),
        help="call language; auto = the caller's lead in the CRM, Uzbek for an unknown number",
    )
    parser.add_argument("--caller-number", default=None, help="the caller's number (+998...)")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logger.remove()
    logger.add(sys.stderr, level="DEBUG" if args.verbose else "WARNING")
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)

    if args.command == "segment":
        from agent.voice.vad import segment_wav

        for seg_ in segment_wav(args.wav):
            print(f"{seg_.start_s:7.2f} - {seg_.end_s:7.2f}  ({seg_.duration_s:.2f}s)")
        return 0

    session = build_session(args)
    result = asyncio.run(session.run())
    s = result.session
    print(
        f"-- outcome={s.outcome} state={s.state} questions_asked={s.questions_asked} "
        f"escalation={s.escalation.reason if s.escalation else '-'} "
        f"recording={result.recording.path if result.recording else '-'}"
    )
    if result.ledger.interrupted:
        print(f"-- interrupted sentences: {len(result.ledger.interrupted)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
