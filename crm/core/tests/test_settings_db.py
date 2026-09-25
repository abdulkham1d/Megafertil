"""DATABASE_URL parsing: connection lifetime (the dev stack runs `runserver`)."""

from __future__ import annotations

from config.settings import database_from_url

URL = "postgres://u:p@db:5432/megafertil"


def test_connections_are_not_kept_by_default(monkeypatch):
    """runserver serves each request on a new thread, so a kept connection is never reused
    and leaks until Postgres refuses clients (2026-09-24). Default: close per request."""
    monkeypatch.delenv("DJANGO_CONN_MAX_AGE", raising=False)
    db = database_from_url(URL)
    assert db["CONN_MAX_AGE"] == 0
    assert db["HOST"] == "db" and db["NAME"] == "megafertil"


def test_connection_lifetime_from_env(monkeypatch):
    monkeypatch.setenv("DJANGO_CONN_MAX_AGE", "60")
    db = database_from_url(URL)
    assert db["CONN_MAX_AGE"] == 60
    assert db["CONN_HEALTH_CHECKS"] is True
