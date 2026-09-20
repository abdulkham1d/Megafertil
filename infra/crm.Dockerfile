# CRM web + Celery worker image. Build context is the repo root:
#   docker build -f infra/crm.Dockerfile .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PYTHONPATH=/app \
    PATH="/opt/venv/bin:$PATH"

COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv

WORKDIR /app
# Dependencies first so code edits do not invalidate the layer.
COPY pyproject.toml uv.lock README.md ./
# retrieval = sentence-transformers + CPU torch for multilingual-e5-large (Phase 1)
RUN uv sync --frozen --no-dev --extra crm --extra retrieval --no-install-project

COPY crm/ ./crm/
COPY kb/source/ ./kb/source/
# The website's free test reuses the agent's routing engine (agent/rules on the
# IntakeFacts schema); PYTHONPATH makes `agent` importable from /app/crm.
COPY agent/__init__.py agent/config.py ./agent/
COPY agent/rules/ ./agent/rules/
COPY agent/intake/__init__.py agent/intake/schema.py ./agent/intake/
COPY infra/crm-entrypoint.sh /usr/local/bin/crm-entrypoint
# strip CR in case the script was edited on Windows (bash rejects a "bash\r" shebang)
RUN sed -i 's/\r$//' /usr/local/bin/crm-entrypoint \
    && chmod +x /usr/local/bin/crm-entrypoint \
    && useradd --create-home --uid 1000 app \
    && chown -R app:app /app
USER app
WORKDIR /app/crm

ENTRYPOINT ["crm-entrypoint"]
CMD ["web"]
