"""Text-mode harness: talk to the agent in a terminal.

    python -m agent.chat --lang ru --backend fake
    python -m agent.chat --lang ru --backend ollama            # local Qwen via Ollama
    python -m agent.chat --lang ru --backend ollama --no-crm   # do not mirror into the CRM

Every agent turn prints state, intent, kb_entry_id and retrieval score. With the CRM
configured (CRM_URL, CRM_TOKEN) the session appears in admin like a call; the KB is
then the CRM's hybrid search, otherwise kb/entries.json with the lexical scorer.

KB answers are spoken verbatim. `--rephrase` (or AGENT_REPHRASE=1) lets the LLM reword
them behind the post-check — experimental, not validated for production (DECISIONS).
"""

from __future__ import annotations

import argparse
import logging
import sys

from agent.config import AgentConfig
from agent.dialogue.controller import DialogueController, Escalation, TurnRecord, TurnSink
from agent.dialogue.phrases import load_phrases
from agent.kb import HttpKB, InMemoryKB
from agent.lang import get_pack
from agent.llm import get_backend

EXIT_WORDS = {"/quit", "/exit", "/q"}


def format_turn(turn: TurnRecord) -> str:
    meta = [f"state={turn.state}"]
    if turn.intent:
        meta.append(f"intent={turn.intent}")
    meta.append(f"kb_entry_id={turn.kb_entry_id if turn.kb_entry_id is not None else '-'}")
    if turn.kb_number:
        meta.append(f"(Q{turn.kb_number})")
    meta.append(f"score={turn.retrieval_score if turn.retrieval_score is not None else '-'}")
    if turn.escalation_reason:
        meta.append(f"escalation={turn.escalation_reason}")
    if turn.latency_ms is not None:
        meta.append(f"{turn.latency_ms}ms")
    return f"AGENT [{' '.join(meta)}]\n  {turn.text}"


def build_controller(args: argparse.Namespace) -> DialogueController:
    config = AgentConfig(lang=args.lang)
    get_pack(args.lang)  # fails early for a language without resources
    llm = get_backend(args.backend)
    sink: TurnSink | None = None
    if args.crm:
        from agent.crm_client import CRMSink

        sink = CRMSink(config)
        kb = HttpKB(config.endpoints.crm_url, config.endpoints.crm_token)
    else:
        kb = InMemoryKB.from_json()
    if not kb.has_language(args.lang):
        sys.exit(
            f"the KB has no speakable {args.lang} entries yet "
            "(CLAUDE.md section 9: no machine translation)"
        )
    return DialogueController(
        lang=args.lang,
        llm=llm,
        kb=kb,
        phrases=load_phrases(args.lang),
        config=config,
        sink=sink,
        rephrase_with_llm=args.backend != "fake" and (config.rephrase or args.rephrase),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--lang", default="ru", choices=("ru", "uz"))
    parser.add_argument("--backend", default="fake", choices=("fake", "ollama", "vllm"))
    parser.add_argument("--no-crm", dest="crm", action="store_false", help="keep the session local")
    parser.add_argument(
        "--rephrase",
        action="store_true",
        help=(
            "EXPERIMENTAL: let the LLM reword KB answers (post-checked, verbatim fallback). "
            "Not validated for production; requires an offline semantic judge on the 9B "
            "before enabling. Default: verbatim."
        ),
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    controller = build_controller(args)
    print(format_turn(controller.start()))
    while not controller.session.closed:
        try:
            line = input("CALLER> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line.lower() in EXIT_WORDS:
            break
        for turn in controller.handle(line):
            print(format_turn(turn))
    s = controller.session
    if not s.closed:
        s.escalation = s.escalation or Escalation("other", "session aborted")
        controller._close()
    print(
        f"-- outcome={s.outcome} state={s.state} questions_asked={s.questions_asked} "
        f"escalation={s.escalation.reason if s.escalation else '-'}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
