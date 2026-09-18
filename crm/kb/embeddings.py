"""Sentence embeddings for KB retrieval: intfloat/multilingual-e5-large on CPU.

One multilingual model for both languages (CLAUDE.md section 4: one vector space, so a
Russian caller question can match an Uzbek KB question later). The model is loaded
lazily on first use and cached for the process. e5 expects an instruction prefix;
question-to-question matching is symmetric, so both sides use "query: ".
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Sequence

from django.conf import settings

log = logging.getLogger(__name__)

QUERY_PREFIX = "query: "
_lock = threading.Lock()
_model = None


def model_name() -> str:
    return settings.KB_EMBEDDING_MODEL


def _load():
    global _model
    with _lock:
        if _model is None:
            from sentence_transformers import SentenceTransformer

            log.info("loading embedding model %s (cpu)", model_name())
            _model = SentenceTransformer(model_name(), device="cpu")
    return _model


def embed(texts: Sequence[str], batch_size: int = 32) -> list[list[float]]:
    """Unit-normalised vectors, one per text (cosine == dot product)."""
    if not texts:
        return []
    model = _load()
    vectors = model.encode(
        [QUERY_PREFIX + t for t in texts],
        batch_size=batch_size,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    return [v.tolist() for v in vectors]


def embed_one(text: str) -> list[float]:
    return embed([text])[0]
