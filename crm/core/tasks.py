"""Celery health task. Real background work (recording post-processing, retention)
arrives with later phases; this proves the worker and broker are wired."""

from celery import shared_task


@shared_task(name="core.ping")
def ping() -> str:
    return "pong"
