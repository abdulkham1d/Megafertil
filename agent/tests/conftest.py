"""Shared fixtures for the routing tests."""

from __future__ import annotations

import pytest

from agent.rules.routing import load_table


@pytest.fixture(scope="session")
def table():
    return load_table()
