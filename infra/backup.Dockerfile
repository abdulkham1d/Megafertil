# Backup job (B3): pg_dump / pg_restore from the same PostgreSQL 16 + pgvector image as
# the db service (the client must be at least the server's major version; the Debian
# client in python:3.11-slim is 15) plus the MinIO client `mc`.
# Build context is the repo root:  docker build -f infra/backup.Dockerfile .
#
# `mc` is taken from the pinned MinIO server image the stack already runs (it ships
# mc RELEASE.2025-08-13T08-35-41Z, a static binary): quay.io/minio/mc serves no image
# for any tag tried, latest included, since MinIO stopped publishing it (checked 2026-09-26).
FROM quay.io/minio/minio:RELEASE.2025-09-07T16-13-09Z AS minio

FROM pgvector/pgvector:pg16

COPY --from=minio /usr/bin/mc /usr/bin/mc
COPY infra/backup/ /opt/backup/
# strip CR in case a script was edited on Windows (bash rejects a "bash\r" shebang).
# `restore` and `restore-check` (B3-2) are on PATH, so backup.sh runs them as commands:
#   docker compose -f infra/docker-compose.yml run --rm backup restore-check
RUN find /opt/backup -name '*.sh' -exec sed -i 's/\r$//' {} + \
    && find /opt/backup -name '*.sh' -exec chmod 0755 {} + \
    && ln -s /opt/backup/restore.sh /usr/local/bin/restore \
    && ln -s /opt/backup/restore_check.sh /usr/local/bin/restore-check \
    && mc --version >/dev/null \
    && pg_dump --version

ENV BACKUP_ROOT=/backups
WORKDIR /opt/backup
ENTRYPOINT ["/opt/backup/backup.sh"]
CMD ["loop"]
