"""Compute (or refresh) question embeddings for every active KB entry.

    manage.py embed_kb              # ru questions with intfloat/multilingual-e5-large
    manage.py embed_kb --lang uz    # once the Uzbek questions exist

Runs on CPU; ~624 questions take well under a minute. Requires PostgreSQL (pgvector).
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from kb.embeddings import embed, model_name
from kb.models import KBEmbedding, KBEntry


class Command(BaseCommand):
    help = "Embed KB questions into pgvector for hybrid retrieval."

    def add_arguments(self, parser):
        parser.add_argument("--lang", default="ru", choices=("ru", "uz"))
        parser.add_argument("--batch-size", type=int, default=32)

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            raise CommandError(
                "embed_kb needs PostgreSQL with pgvector (run it in the compose stack)"
            )
        lang = options["lang"]
        field = f"question_{lang}"
        entries = list(
            KBEntry.objects.filter(active=True).exclude(**{field: ""}).order_by("number")
        )
        if not entries:
            raise CommandError(f"no active entries with {field}; run ingest_kb first")
        vectors = embed([getattr(e, field) for e in entries], batch_size=options["batch_size"])
        name = model_name()
        written = 0
        for entry, vector in zip(entries, vectors, strict=True):
            KBEmbedding.objects.update_or_create(
                entry=entry, lang=lang, defaults={"model_name": name, "vector": vector}
            )
            written += 1
        self.stdout.write(f"embedded {written} {lang} questions with {name}")
