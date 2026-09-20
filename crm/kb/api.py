"""KB endpoints for the agent worker: hybrid search and entry lookup by number."""

from __future__ import annotations

from typing import Literal

from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from pydantic import Field

from kb.models import KBEntry
from kb.retrieval import search

router = Router(tags=["kb"])


class SearchIn(Schema):
    query: str = Field(min_length=1, max_length=2000)
    lang: Literal["uz", "ru"] = "ru"
    top_k: int = Field(default=3, ge=1, le=10)
    # Diagnostic only (retrieval regression set): also rank needs_review entries. The
    # agent never sets it, and the controller refuses to speak such a hit anyway.
    include_review: bool = False


class HitOut(Schema):
    entry_id: int
    number: int
    lang: str
    question: str
    answer: str
    section: str
    risk_tier: int
    needs_review: bool
    active: bool
    score: float
    vec_score: float
    fts_score: float
    cosine: float | None = None
    uz_status: str = "missing"


class EntryOut(Schema):
    id: int
    number: int
    section: str
    question_ru: str
    answer_ru: str
    question_uz: str
    answer_uz: str
    risk_tier: int
    needs_review: bool
    active: bool
    uz_status: str


@router.post("/search", response=list[HitOut], summary="Hybrid search over speakable KB questions")
def api_search(request: HttpRequest, payload: SearchIn):
    return search(payload.query, payload.lang, payload.top_k, include_review=payload.include_review)


@router.get("/entries/{number}", response=EntryOut, summary="One KB entry by its number")
def api_entry(request: HttpRequest, number: int):
    return get_object_or_404(KBEntry, number=number)


@router.get("/status", summary="How many entries are speakable per language")
def api_status(request: HttpRequest):
    speakable = KBEntry.objects.filter(active=True, needs_review=False)
    return {
        "entries": KBEntry.objects.count(),
        "speakable": speakable.count(),
        "languages": {
            "ru": speakable.exclude(answer_ru="").count(),
            # Uzbek: approved texts only (rule 11) — drafts are never spoken
            "uz": speakable.filter(uz_status="approved").exclude(answer_uz="").count(),
        },
    }
