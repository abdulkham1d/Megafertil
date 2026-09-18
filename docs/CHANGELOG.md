# Changelog

All notable changes to this project. Format: one section per phase milestone,
newest first.

## Phase 1 — KB, rules, text-mode agent (2026-09-18)

Added
- `crm/kb/ingest/`: PDF parser (pypdf), risk-tier classifier, report writer;
  `manage.py ingest_kb` upserts all 624 entries by number (seeded rows updated, never
  duplicated), flags Q65/112/193/233/348/381/399, writes `kb/INGEST_REPORT.md` and
  `kb/entries.json`. The PDF has 9 sections; the report says so.
- Retrieval in the CRM: `KBEmbedding` (pgvector, HNSW), Russian FTS index,
  `multilingual-e5-large` on CPU (`manage.py embed_kb`), hybrid noisy-OR fusion,
  `POST /api/kb/search`, `GET /api/kb/entries/{n}`, `GET /api/kb/status`,
  `manage.py probe_kb` for calibration.
- `agent/`: LLM interface with vllm / ollama / fake backends and constrained-JSON
  validation (retry once, then escalate); Russian language pack (number words,
  lexicon); intake schema + deterministic extraction safety net; `routing.yaml` +
  `routing.py` + `hard_stops.py`; grounded rephrase with post-check; dialogue state
  machine (section 6) with question budget, off-topic limit, clarification flow,
  callbacks; bilingual `phrases.yaml`; CRM turn sink; `python -m agent.chat` CLI.
- 32 persona YAMLs + runner asserting outcome, no needs_review text, traceable turns.
- Compose: CRM image now includes the retrieval extra (CPU torch), `kb/` bind mount,
  HF cache bind mount, opt-in `ollama` service (`--profile llm`).
- Tests: 357 total (109 bench, 104 CRM, 144 agent incl. 32 personas), 91 % coverage, ruff clean.

Verified on the compose stack: `ingest_kb` (624 rows, 9 sections, 13 seeded rows updated),
`embed_kb` with multilingual-e5-large, fusion calibrated with `probe_kb`, and a manual
Russian conversation on Ollama (`qwen3.5:0.8b`) reaching RECOMMEND_PRODUCT with Q79/Q511/Q9
cited, visible in admin as call #6.

## Phase 3a — CRM backend (2026-09-18)

Plan
- Build order changed by the owner: 3a → 1 → 0 → 2 → 3b → 4 → 5 (Phase 0 postponed
  until audio can be recorded). CLAUDE.md §11/§12 and docs/DECISIONS.md updated.

Added
- `crm/`: Django 5.2 project with apps `core`, `leads`, `calls`, `kb`, `escalations`;
  models exactly per CLAUDE.md §10 (+ `Escalation.assigned_to` / `resolved_at`).
- Django admin in Russian (gettext catalogue `crm/locale/ru`, compiled by the
  pure-Python `compile_translations` command): Call page with audio player and
  transcript table; Escalations open by default with assign/resolve actions;
  KB entries filtered to *needs review* with an `approve` action gated by the custom
  `kb.approve_kbentry` permission; Leads with status filter.
- Roles as groups `admin` / `consultant`, created on every `migrate`.
- Ninja API with service-token auth: `POST /api/calls/start`, `/api/calls/{id}/turns`,
  `/api/calls/{id}/finish` (recording → MinIO), `POST /api/leads`. Contract in `crm/API.md`.
- Recording storage abstraction (MinIO / local folder) and an authenticated streaming
  view with HTTP range support for the admin player.
- `simulate_call --lang uz|ru --outcome …`: scripted bilingual demo calls (9–11 turns,
  intake, escalation, silent WAV) that seed 13 real KB entries when the KB is empty.
- `create_service_token`, `create_demo_users`, `ensure_bucket` commands.
- `infra/docker-compose.yml`: PostgreSQL (pgvector), Redis, MinIO, CRM, Celery worker;
  `infra/crm.Dockerfile` + entrypoint (migrate, translations, bucket, demo users).
  The GPU bench container moved behind the `bench` compose profile.
- 98 CRM tests (models, services, API, permissions, admin pages, commands, .mo compiler);
  suite total 207, coverage 95 %, ruff clean.

Verified on the compose stack (PostgreSQL + MinIO + Redis + Celery): two `simulate_call`
runs visible in admin with a playable recording streamed from MinIO and a readable
transcript; consultant resolves an escalation but cannot approve a KB entry (403 on
user management); admin approval sets `approved_by` / `approved_at`.

## Phase 0 — harness (2026-09-17)

Added
- Repository scaffold: `pyproject.toml` (uv, ruff, pytest, 80% coverage floor),
  `.gitignore`, `infra/.env.example`, `infra/docker-compose.yml` (bench container).
- `bench/`: Phase 0 validation harness — STT benchmark (`bench.stt.run`,
  `bench.stt.convert`), TTS benchmark (`bench.tts.run`, `bench.tts.ratings`),
  report builder (`bench.report`), recording inventory (`bench.check_audio`),
  model download script, 109 unit tests (92% coverage).
- `bench/data/phrases.yaml`: 20 caller-style reference transcripts (10 uz, 10 ru,
  two code-mixed) covering every domain term from CLAUDE.md section 11.
- `bench/data/tts_answers.yaml`: 10 tier-1 KB answers for the listening test
  (ru verbatim + spoken form, uz draft).
- `bench/LICENSES.md`: license audit of every candidate model and runtime with
  links; three TTS "candidates" from CLAUDE.md rejected as non-commercial or
  inaccessible.
- `bench/REPORT.md`: report template with generated-table markers.
- `docs/DECISIONS.md`: initial decision log.
- Client PDF moved to `kb/source/Мега_фертил_624.pdf`.

Pending (needs the owner)
- Recordings (clean + phone), model downloads on the GPU box, benchmark runs,
  three native listeners, recommendations in `bench/REPORT.md`, owner review.
