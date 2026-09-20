import logging
import threading

from django.apps import AppConfig
from django.conf import settings
from django.utils.translation import gettext_lazy as _

log = logging.getLogger(__name__)


class KbConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "kb"
    verbose_name = _("Knowledge base")

    def ready(self):
        # The embedding model (~2.2 GB) loads lazily on the first search, which costs the
        # first caller of a fresh process ~19 s (measured, Phase 2a). The web service
        # sets KB_EMBEDDING_WARMUP=1 and loads it in the background at start-up.
        if settings.KB_EMBEDDING_WARMUP:
            threading.Thread(target=self._warm_up, name="kb-embedding-warmup", daemon=True).start()

    @staticmethod
    def _warm_up():
        try:
            from kb.embeddings import embed_one

            embed_one("warm-up")
            log.info("embedding model warmed up")
        except Exception as exc:
            log.warning("embedding warm-up failed: %s", exc)
