"""Shared fixtures: offline KB, fake LLM, routing table, controller factory."""

from __future__ import annotations

import json

import pytest

from agent.config import ENTRIES_JSON, AgentConfig
from agent.crm_client import MemorySink
from agent.dialogue.controller import DialogueController
from agent.dialogue.phrases import load_phrases
from agent.kb import InMemoryKB
from agent.llm.fake import FakeBackend
from agent.rules.routing import load_table


@pytest.fixture(scope="session")
def entries() -> list[dict]:
    return json.loads(ENTRIES_JSON.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def kb(entries) -> InMemoryKB:
    return InMemoryKB(entries)


@pytest.fixture(scope="session")
def table():
    return load_table()


@pytest.fixture(scope="session")
def needs_review_numbers(entries) -> set[int]:
    return {e["number"] for e in entries if e["needs_review"]}


@pytest.fixture
def make_controller(kb, table):
    def factory(*, llm=None, lang="ru", config=None, sink=None, rephrase_with_llm=False):
        return DialogueController(
            lang=lang,
            llm=llm or FakeBackend(),
            kb=kb,
            phrases=load_phrases(lang),
            config=config or AgentConfig(lang=lang),
            table=table,
            sink=sink or MemorySink(),
            rephrase_with_llm=rephrase_with_llm,
        )

    return factory


def run_script(controller: DialogueController, turns: list[str]):
    controller.start()
    for line in turns:
        if controller.session.closed:
            break
        controller.handle(line)
    return controller.session
