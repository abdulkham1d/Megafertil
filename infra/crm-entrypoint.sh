#!/usr/bin/env bash
# Entrypoint for the CRM image. `web` migrates, prepares demo users/bucket/translations
# and serves; `worker` runs Celery; anything else is passed to manage.py.
set -euo pipefail

wait_for_db() {
  for i in $(seq 1 60); do
    if python manage.py check --database default >/dev/null 2>&1; then return 0; fi
    echo "waiting for database ($i)"; sleep 2
  done
  echo "database not reachable"; exit 1
}

case "${1:-web}" in
  web)
    wait_for_db
    python manage.py migrate --noinput
    python manage.py compile_translations
    python manage.py ensure_bucket
    if [ "${DJANGO_CREATE_DEMO_USERS:-0}" = "1" ]; then
      python manage.py create_demo_users
    fi
    # Fills an empty database with the website content (a hosted copy has no shell).
    if [ "${DJANGO_BOOTSTRAP_SITE:-0}" = "1" ]; then
      python manage.py bootstrap_site
    fi
    # --insecure: serve admin static files even with DJANGO_DEBUG=0 (dev stack; a real
    # static server arrives with Phase 5 hardening). DJANGO_BIND is "[::]:$PORT" on Railway
    # (its private network is IPv6).
    exec python manage.py runserver --insecure --noreload "${DJANGO_BIND:-0.0.0.0:8000}"
    ;;
  worker)
    wait_for_db
    exec celery -A config worker --loglevel="${CELERY_LOG_LEVEL:-info}" --concurrency="${CELERY_CONCURRENCY:-2}"
    ;;
  manage)
    shift
    exec python manage.py "$@"
    ;;
  *)
    exec "$@"
    ;;
esac
