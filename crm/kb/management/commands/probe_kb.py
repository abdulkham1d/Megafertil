"""Show raw retrieval signals for a query: cosine, lexical coverage and the fused score
of the top candidates. Used to calibrate KB_RETRIEVAL_COS_LO / COS_HI (docs/DECISIONS.md)
and to debug a surprising answer.

    manage.py probe_kb "Сколько капсул в упаковке?" "Как хранить препарат?"
"""

from __future__ import annotations

from django.conf import settings
from django.core.management.base import BaseCommand

from kb.embeddings import embed_one
from kb.models import KBEntry
from kb.retrieval import fuse, lexical_candidates, scale_cosine, vector_candidates


class Command(BaseCommand):
    help = "Print cosine / lexical / fused score for the top KB candidates of each query."

    def add_arguments(self, parser):
        parser.add_argument("queries", nargs="+")
        parser.add_argument("--lang", default="ru")
        parser.add_argument("--top", type=int, default=5)

    def handle(self, *args, **options):
        lang = options["lang"]
        self.stdout.write(
            f"settings: COS_LO={settings.KB_RETRIEVAL_COS_LO} COS_HI={settings.KB_RETRIEVAL_COS_HI}"
        )
        for query in options["queries"]:
            vec = vector_candidates(embed_one(query), lang, include_review=False)
            lex = lexical_candidates(query, lang, include_review=False)
            ids = set(vec) | set(lex)
            entries = {e.id: e for e in KBEntry.objects.filter(id__in=ids)}
            rows = []
            for entry_id in ids:
                cos = vec.get(entry_id)
                lexical = lex.get(entry_id, 0.0)
                v = scale_cosine(cos) if cos is not None else 0.0
                rows.append((fuse(v, lexical), cos, lexical, entries[entry_id]))
            rows.sort(key=lambda r: r[0], reverse=True)
            self.stdout.write(f"\n{query}")
            for fused, cos, lexical, e in rows[: options["top"]]:
                cos_s = f"{cos:.3f}" if cos is not None else "  -  "
                label = f"Q{e.number:<3} {e.question_ru[:70]}"
                self.stdout.write(f"  {fused:.3f}  cos={cos_s} lex={lexical:.3f}  {label}")
