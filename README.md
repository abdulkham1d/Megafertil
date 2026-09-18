# Mega Fertil — voice consultation agent + mini CRM

Bilingual (Uzbek / Russian) phone consultation agent for Perfect Pharma's Mega
Fertil Premium, plus a small CRM. Self-hosted, open-weight models only, data stays
in Uzbekistan. The full contract for how this is built is in [CLAUDE.md](CLAUDE.md);
read it first.

## Status

Build order (CLAUDE.md §11): **3a → 1 → 0 → 2 → 3b → 4 → 5**.

| Phase | Scope | State |
|---|---|---|
| 3a | CRM backend (Django admin + API + compose stack) | accepted 2026-09-18 |
| 1 | KB ingest + retrieval + rules + text-mode agent | **built and verified** — owner to review |
| 0 | STT/TTS validation benchmark | harness ready (`bench/`); postponed until audio can be recorded |
| 2 | Voice pipeline (local) | after 0 |
| 3b | Landing page | blocked until the client TZ (PDF) arrives |
| 4 | Telephony | blocked: needs a SIP trunk with ≥ 4 channels **and** Phase 0 reviewed |
| 5 | Hardening | last |

## Layout

```
agent/      text-mode agent: llm/ (vllm, ollama, fake), lang/, intake/, rules/, dialogue/, chat.py
crm/        Django 5 project: config/, core/, leads/, calls/, kb/ (+ kb/ingest), escalations/, API.md
bench/      Phase 0 benchmark harness, LICENSES.md, REPORT.md   (see bench/README.md)
kb/         source/ (client PDF, never edited), entries.json + INGEST_REPORT.md (generated)
docs/       DECISIONS.md (every model/threshold/design choice), CHANGELOG.md
infra/      docker-compose.yml, crm.Dockerfile, crm-entrypoint.sh, .env.example
web/        arrives in Phase 3b
```

## Run the CRM (Docker)

Prerequisites: Docker Desktop / Docker Engine with Compose v2.

```bash
cp infra/.env.example infra/.env
```

Edit `infra/.env`: set `DJANGO_SECRET_KEY`, the two `DEMO_*_PASSWORD`s, `POSTGRES_PASSWORD`,
`MINIO_ROOT_PASSWORD`. Then:

```bash
docker compose -f infra/docker-compose.yml up --build
```

If another project already uses ports 8000 or 9001 on your machine, set `CRM_PORT` and
`MINIO_CONSOLE_PORT` in `infra/.env` (and match `DJANGO_CSRF_TRUSTED_ORIGINS`); the
database and Redis ports are not published at all.

That starts PostgreSQL (pgvector), Redis, MinIO, the CRM and a Celery worker; the CRM
container runs migrations, compiles the Russian catalogue, creates the recordings
bucket and the demo users (`admin` / `consultant`, passwords from `.env`), then serves
http://localhost:8000/admin/ . MinIO's console is on http://localhost:9001/ .

Create two demo calls (Uzbek + Russian) with transcripts, intake, an escalation and a
playable (silent) recording:

```bash
docker compose -f infra/docker-compose.yml exec crm python manage.py simulate_call --lang uz --outcome recommend_product
```

```bash
docker compose -f infra/docker-compose.yml exec crm python manage.py simulate_call --lang ru --outcome escalate_human
```

Outcomes: `route_andrologist`, `route_reproductologist`, `recommend_product`,
`route_doctor_and_product`, `escalate_human`, `escalate_qa`, `no_answer`, `voicemail`.
Options: `--phone +998…`, `--seed N` (repeatable dialogue), `--no-recording`.

Issue an API token for the agent worker (printed once):

```bash
docker compose -f infra/docker-compose.yml exec crm python manage.py create_service_token --name agent-worker
```

The API contract is in [crm/API.md](crm/API.md).

### What to check in admin

- **Звонки** → a call → audio player + transcript table (speaker, language, intent,
  state, KB entry link, retrieval score, latency).
- **Эскалации** → opens on unresolved items; actions *Назначить … мне* and
  *Отметить … решёнными*. Log in as `consultant` to confirm both work.
- **Записи базы знаний** → opens on *Ожидают проверки* (Q65); action *Утвердить…* is
  available to `admin` only — `consultant` does not see it.
- **Лиды** → filter by status in the right sidebar.

### Troubleshooting Docker Desktop on Windows

If Docker Desktop shows *"An unexpected error occurred … remove …\dockerInference:
The file cannot be accessed by the system"* (or the same for
`docker-secrets-engine\engine.sock`), it is choking on a stale Unix-socket file from an
unclean shutdown. Fix: quit Docker Desktop, rename `%LOCALAPPDATA%\Docker\run` and
`%LOCALAPPDATA%\docker-secrets-engine` (e.g. add `.stale`), and turn off *Docker AI /
Model Runner* in Settings (it is what creates those sockets). Docker recreates the folders.


## Phase 1: KB, retrieval and the text agent

With the stack up (previous section):

```bash
docker compose -f infra/docker-compose.yml exec crm python manage.py ingest_kb
```

parses `kb/source/Мега_фертил_624.pdf`, upserts all 624 `KBEntry` rows (the 13 rows
seeded by `simulate_call` are updated, never duplicated), flags the review list, and
writes `kb/INGEST_REPORT.md` + `kb/entries.json` back into the repo.

```bash
docker compose -f infra/docker-compose.yml exec crm python manage.py embed_kb
```

downloads `intfloat/multilingual-e5-large` (≈2.2 GB, once, into `models/hf-cache`) and
embeds the Russian questions into pgvector. `manage.py probe_kb "..."` prints the raw
cosine / full-text / fused scores for calibration.

Local LLM (nothing installed on the host; the model is 1 GB):

```bash
docker compose -f infra/docker-compose.yml --profile llm up -d ollama
```

```bash
docker compose -f infra/docker-compose.yml exec ollama ollama pull qwen3.5:0.8b
```

Talk to the agent. With `CRM_URL` / `CRM_TOKEN` set (token from
`create_service_token`) the session is mirrored into admin as a call, and the KB is the
CRM's hybrid search; with `--no-crm` it runs fully offline on `kb/entries.json`:

```bash
CRM_URL=http://localhost:8010 CRM_TOKEN=<token> uv run python -m agent.chat --lang ru --backend ollama
```

```bash
uv run python -m agent.chat --lang ru --backend fake --no-crm
```

Every agent turn prints `state`, `intent`, `kb_entry_id`, retrieval `score` and, when it
escalates, the reason. `--backend vllm` targets the production endpoint (`VLLM_URL`,
`VLLM_MODEL`). `--verbatim` speaks KB answers as written (recommended for models under
~4B, see DECISIONS). `--lang uz` refuses to start until the KB has Uzbek answers.

Tests, including the 32 persona conversations, run on the fake backend with no model
and no database:

```bash
uv run pytest agent
```

## Run tests and lint (laptop, no Docker)

Prerequisites: Python 3.11+, [uv](https://docs.astral.sh/uv/).

```bash
uv sync --extra bench --extra crm
```

```bash
uv run pytest
```

```bash
uv run ruff check . && uv run ruff format --check .
```

Tests run on SQLite with recordings in a temp folder; the compose stack is the
PostgreSQL/MinIO path. The CRM also runs on the laptop without Docker:

```bash
cd crm && uv run python manage.py migrate && uv run python manage.py compile_translations && uv run python manage.py runserver
```

(SQLite at `crm/db.sqlite3`, recordings under `crm/recordings_local/`, Celery eager.)

## Phase 0 benchmark

Documented step by step in [bench/README.md](bench/README.md); it waits for recorded
audio. The GPU container is behind a compose profile:

```bash
docker compose -f infra/docker-compose.yml --profile bench run --rm bench
```

## Working rules (short form)

- Build order above; the owner signs off each phase's "done" before the next starts.
- No model is used before its license is recorded in `bench/LICENSES.md` with a link.
- Every model/threshold/design decision gets a line in `docs/DECISIONS.md`.
- Routing and medical rules are data (`agent/rules/routing.yaml`), never prompts,
  never invented by the developer or the LLM.
