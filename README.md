# Mega Fertil — voice consultation agent + mini CRM

Bilingual (Uzbek / Russian) phone consultation agent for Perfect Pharma's Mega
Fertil Premium, plus a small CRM. Self-hosted, open-weight models only, data stays
in Uzbekistan. The full contract for how this is built is in [CLAUDE.md](CLAUDE.md);
read it first.

## Status

Build order (CLAUDE.md §11): **3a → 1 → 2a → 3b-1 → 0 → 3b-2a → 2b → 3b-2b → 4 → 5**.

| Phase | Scope | State |
|---|---|---|
| 3a | CRM backend (Django admin + API + compose stack) | accepted 2026-09-18 |
| 1 | KB ingest + retrieval + rules + text-mode agent | accepted 2026-09-18 (incl. 1.1) |
| 2a | Voice plumbing on CPU, Russian (mic/WAV transports, Silero, faster-whisper, Piper, barge-in, recording, stage latencies) | built and verified 2026-09-19 — owner to do the mic session |
| 3b-1 | Consultant CRM UI (`crm-ui/`: KB review with Uzbek drafts and approvals, calls with recordings and transcripts) | **built 2026-09-19** — owner to check |
| 0 | STT/TTS validation benchmark | harness ready (`bench/`); postponed until audio can be recorded |
| 2b | Voice performance on the GPU (§3 latency targets) | after 0 |
| 3b-2a | MegaFertil website per the client TZ (`web/`, Vike; test, order, content, SEO; CRM extensions) | **built 2026-09-20** — owner to run the phone acceptance (plan in `plans/`) |
| 3b-2b | Site AI chat, Telegram sync, messaging, payments, ad analytics | after 3b-2a; needs credentials |
| 4 | Telephony | blocked: needs a SIP trunk with ≥ 4 channels **and** Phase 0 reviewed |
| 5 | Hardening | last |

## Layout

```
agent/      text-mode agent: llm/ (vllm, ollama, fake), lang/, intake/, rules/, dialogue/, chat.py
agent/voice/  Phase 2a voice loop: Pipecat pipeline, transports (local, wav), stt, tts, vad,
            dialogue glue, recording, fixtures/ (plumbing WAVs, not a benchmark)
crm/        Django 5 project: config/, core/, leads/, calls/, kb/ (+ kb/ingest), escalations/
crm-ui/     React + TypeScript + Vite consultant UI (Phase 3b-1): src/ (pages, api, i18n), e2e/
bench/      Phase 0 benchmark harness, LICENSES.md, REPORT.md   (see bench/README.md)
kb/         source/ (client PDF, never edited), entries.json + INGEST_REPORT.md (generated)
docs/       DECISIONS.md (every model/threshold/design choice), CHANGELOG.md, API.md
infra/      docker-compose.yml, crm.Dockerfile, crm-entrypoint.sh, crm-ui.Dockerfile, crm-ui.nginx.conf, .env.example
web/        MegaFertil public website (Phase 3b-2a): Vike pages/, server/, e2e/
plans/      blueprints for multi-session work
TZ/         the client's brief for the website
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

That starts PostgreSQL (pgvector), Redis, MinIO, the CRM, a Celery worker and the
consultant UI; the CRM container runs migrations, compiles the Russian catalogue,
creates the recordings bucket and the demo users (`admin` / `consultant`, passwords
from `.env`), then serves http://localhost:8000/admin/ . The consultant UI is on
http://localhost:8080/ (`CRM_UI_PORT`), MinIO's console on http://localhost:9001/ .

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

The API contract is in [docs/API.md](docs/API.md).

The admin wears the django-jazzmin skin (`crm/config/jazzmin.py`: branding, menu order,
icons — no behaviour). The laptop's Wi-Fi address must be in `DJANGO_ALLOWED_HOSTS` /
`DJANGO_CSRF_TRUSTED_ORIGINS` to open the admin from a phone.

### What to check in admin

- **Звонки** → a call → audio player + transcript table (speaker, language, intent,
  state, KB entry link, retrieval score, latency).
- **Эскалации** → opens on unresolved items; actions *Назначить … мне* and
  *Отметить … решёнными*. Log in as `consultant` to confirm both work.
- **Записи базы знаний** → opens on *Ожидают проверки* (Q65); action *Утвердить…* is
  available to `admin` only — `consultant` does not see it.
- **Лиды** → filter by status in the right sidebar.

Administrator action log (TZ §21): admin -> "Администрирование" -> log entries (/admin/admin/logentry/). Admin role only (superuser or the admin group), read-only. Filter by action type, content type and user; search by object, message or username. It lists the admin forms' add / change / delete, the custom admin actions, the CRM UI KB review actions, and logins and logouts. Phone numbers are masked.

### Troubleshooting Docker Desktop on Windows

If Docker Desktop shows *"An unexpected error occurred … remove …\dockerInference:
The file cannot be accessed by the system"* (or the same for
`docker-secrets-engine\engine.sock`), it is choking on a stale Unix-socket file from an
unclean shutdown. Fix: quit Docker Desktop, rename `%LOCALAPPDATA%\Docker\run` and
`%LOCALAPPDATA%\docker-secrets-engine` (e.g. add `.stale`), and turn off *Docker AI /
Model Runner* in Settings (it is what creates those sockets). Docker recreates the folders.

If every CRM request returns 500 and the log says *"sorry, too many clients already"*,
Postgres ran out of connections. The CRM runs `runserver`, which starts a thread per request,
so keep `DJANGO_CONN_MAX_AGE=0` (the default) in `infra/.env`, then restart it:
`docker compose -f infra/docker-compose.yml restart crm worker`.

To open the site, the CRM UI or the admin from a phone on the same Wi-Fi, add the laptop's
LAN address (`ipconfig`, the IPv4 of the Wi-Fi adapter) to `DJANGO_ALLOWED_HOSTS` and, with the
ports, to `DJANGO_CSRF_TRUSTED_ORIGINS` in `infra/.env`, then
`docker compose -f infra/docker-compose.yml up -d crm worker`. The address can change when the
router restarts.

If the CRM UI shows a login error while the admin works, and `docker compose ... logs crm-ui`
says *connect() failed (111: Connection refused)*, the crm-ui image predates 2026-09-28: its
nginx kept the CRM container's old address after crm was recreated. Rebuild it
(`docker compose -f infra/docker-compose.yml up -d --build crm-ui`); since then nginx asks
Docker's DNS again every 10 s. `docker compose -f infra/docker-compose.yml restart crm-ui` also
clears it.


## Backups

A `backup` service backs up the database and the MinIO buckets to a directory on this machine. `docker compose ... up` starts it with the rest of the stack. It sleeps until `BACKUP_AT` (default `02:30`, Asia/Tashkent) and runs one backup every night.

Run one backup now (it exits 0 or prints a `FAILED` line and exits non-zero):

```bash
docker compose -f infra/docker-compose.yml run --rm backup once
docker compose -f infra/docker-compose.yml logs backup      # the nightly runs
```

Where the files go: `BACKUP_DIR` in `infra/.env`. The default is `../backups`, relative to `infra/`, which is `backups/` in the repo root and is gitignored.

- `pg/<UTC stamp>.dump`: `pg_dump -Fc` of the database, checked with `pg_restore --list` before it is kept.
- `pg/<UTC stamp>.json`: the manifest. It records the dump size and sha256, the server version, and the row counts of the key tables (leads, calls, turns, escalations, KB entries, orders, test submissions, visits, users, admin log), taken in the same snapshot as the dump.
- `minio/recordings/` and `minio/site-media/`: an `mc mirror --overwrite` of the two buckets. Objects are never removed from the mirror, even when they are deleted in MinIO.

Retention (`BACKUP_KEEP_DAILY=14`, `BACKUP_KEEP_WEEKLY=8`): the newest dump of each of the last 14 days is kept, plus the newest dump of each of the last 8 weeks, which is normally the Sunday night dump. Days and weeks are counted in Tashkent time. Older dumps and their manifests are deleted after each successful backup. The bucket mirrors are not rotated.

Rotation test (no database needed):

```bash
docker compose -f infra/docker-compose.yml run --rm --entrypoint bash backup /opt/backup/tests/rotation_test.sh   # prints ROTATION OK
```

Important:
- The dumps and recordings hold personal data, unencrypted. Files are written owner-only (umask 077). On a Linux server, keep the directory at `chmod 700`, and never put it in a cloud-synced folder (CLAUDE.md rule 12).
- A backup on the same disk is not disaster recovery. Where the off-machine copy lives (inside Uzbekistan) and encryption at rest are open owner decisions.

### Restore

The backup image has two more commands: `restore` and `restore-check`. Both read the files in `BACKUP_DIR` (mounted at `/backups`). By default they write only to a scratch database, `megafertil_restore_check`, and a scratch bucket, `restore-check`. Exit codes: 0 done, 1 failed, 2 refused or bad arguments (nothing was written).

**Restore check.** Run it after every change to the backup setup, and once a month:

```bash
docker compose -f infra/docker-compose.yml run --rm backup restore-check              # prints RESTORE OK
docker compose -f infra/docker-compose.yml run --rm backup restore-check --self-test  # must exit 1
docker compose -f infra/docker-compose.yml run --rm --no-deps --entrypoint bash backup /opt/backup/tests/restore_test.sh   # prints RESTORE TEST OK
```

What the check does:

1. It takes a fresh backup (`backup.sh once`).
2. It restores that dump into `megafertil_restore_check`, which is dropped and recreated first.
3. It compares every row count in the manifest with `SELECT count(*)` in the restored copy.
4. It restores the newest mirrored recording into the bucket `restore-check` and compares its sha256 with the original.
5. It drops the scratch database and bucket, also on failure, and prints `RESTORE OK`.

It never takes a target, so it cannot write to the live database. `--skip-backup` checks the newest existing dump instead of taking a new one, and `--dump <stamp>` checks a given dump. `--self-test` raises one count in a temporary copy of the manifest, so the check must fail with exit 1. The restore test starts a private PostgreSQL inside the container and does not touch the stack.

**Look at a backup without touching anything live:**

```bash
docker compose -f infra/docker-compose.yml run --rm backup restore latest          # or a stamp, e.g. 20260926T213000Z
docker compose -f infra/docker-compose.yml exec db psql -U megafertil -d megafertil_restore_check
docker compose -f infra/docker-compose.yml run --rm backup restore --drop-scratch  # drop the scratch database and bucket
```

**A real restore, step by step.** The order matters:

1. Pick the dump: `ls backups/pg`. A dump from another copy goes into `backups/pg/` together with its `.json`, so its sha256 is checked. Prove it first: `docker compose -f infra/docker-compose.yml run --rm backup restore-check --dump <stamp>`.
2. If the database is still readable, keep its current state as well: `docker compose -f infra/docker-compose.yml run --rm backup once`.
3. Stop everything that writes to the database. The site stays up, but its forms fail until crm is back:
   `docker compose -f infra/docker-compose.yml stop crm worker`
4. Restore the database:
   `docker compose -f infra/docker-compose.yml run --rm backup restore <stamp> --target megafertil --yes-i-know`
   The dump is restored into `megafertil_restoring` first and swapped in only when that succeeded. The previous database is kept as `megafertil_pre_<UTC stamp>`. If any session is still open (crm, worker, a psql, a nightly backup that is running), the restore is refused and nothing changes.
5. Restore the recordings and the site media, if they were lost:
   `docker compose -f infra/docker-compose.yml run --rm backup restore --media recordings --target-bucket recordings --yes-i-know`
   `docker compose -f infra/docker-compose.yml run --rm backup restore --media site-media --target-bucket site-media --yes-i-know`
   This never uses `--overwrite` or `--remove`: objects already in the bucket stay as they are. `--object <key>` restores one object.
6. Start the services again. crm applies migrations on start: `docker compose -f infra/docker-compose.yml start crm worker`
7. Check the admin (leads, calls with audio, orders). Then drop the kept copy, which also holds personal data:
   `docker compose -f infra/docker-compose.yml exec db psql -U megafertil -d postgres -c 'DROP DATABASE "megafertil_pre_<UTC stamp>";'`

Without `--yes-i-know`, a restore over the live database or into a live bucket is refused. `postgres`, `template0` and `template1` are always refused.

The scratch database and any `megafertil_pre_*` copy hold personal data like the dumps (see Important above); drop them when you are done.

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

The client's Uzbek translation (`kb/source/Mega_Fertil_624_savol_javob_UZ.pdf`) is loaded
as drafts and the Uzbek questions embedded with:

```bash
docker compose -f infra/docker-compose.yml exec crm python manage.py ingest_kb_uz
docker compose -f infra/docker-compose.yml exec crm python manage.py embed_kb --lang uz
```

`ingest_kb_uz` matches entries by number, refuses to write when the PDF does not parse
cleanly, never overwrites approved Uzbek text, keeps drafts typed in the CRM UI unless
`--replace-drafts`, and writes `kb/INGEST_REPORT_UZ.md`. Nothing is spoken or shown in
Uzbek until an admin approves the entry in the consultant UI (`uz_status = approved`).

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
`VLLM_MODEL`). `--lang uz` refuses to start until the KB has Uzbek answers.

KB answers are spoken **verbatim** in every backend, wrapped in a short acknowledgement
and a follow-up from `agent/dialogue/phrases.yaml`. `--rephrase` (or `AGENT_REPHRASE=1`)
lets the LLM reword them behind the post-check — experimental, **not validated for
production; requires an offline semantic judge on the 9B before enabling** (DECISIONS).

Tests, including the 33 persona conversations, run on the fake backend with no model
and no database:

```bash
uv run pytest agent
```

### Retrieval regression set (opt-in, needs the running stack)

`agent/tests/retrieval/regression.yaml` holds ~80 caller-style Russian paraphrases mapped
to their KB entry (every section, the `needs_review` topics) plus 10 out-of-KB questions.
It runs against the CRM's real hybrid search and prints top-1 accuracy, the score-band
distribution and the misses; the baseline is recorded in `docs/DECISIONS.md`:

```bash
KB_REGRESSION=1 CRM_URL=http://localhost:8010 CRM_TOKEN=<token> uv run pytest agent/tests/retrieval -s -m regression
```

## Phase 2a: the voice loop on this laptop (CPU, Russian)

Install the voice extra (Pipecat, faster-whisper, PyAudio, Piper):

```bash
uv sync --extra bench --extra crm --extra agent --extra voice
```

Models download on first use into `models/` (gitignored): faster-whisper `small`
(~460 MB, MIT) and the Piper voice `ru_RU-denis-medium` (~60 MB, CC0). Silero VAD ships
with Pipecat. Nothing over 1 GB.

Talk to the agent through the microphone and speakers (the CRM mirrors the session as a
call with the two-channel recording, the transcript, kb ids and per-stage latencies):

```bash
CRM_URL=http://localhost:8010 CRM_TOKEN=<token> uv run python -m agent.voice --backend ollama --transport local --lang ru
```

```bash
uv run python -m agent.voice --backend fake --transport local --no-crm --lang ru
```

Say something like «Мы с мужем планируем ребёнка восемь месяцев», answer the intake
questions, ask «Как правильно хранить препарат?», and interrupt the agent mid-sentence:
the TTS stops within 300 ms and the cut sentence is logged (`interrupted_after_ms` on
the Turn). Ctrl-C ends the session early (it is still finished in the CRM).

The same loop, driven by the fake LLM with Piper-synthesised caller audio through the
WAV transport (`agent/voice/fixtures/` — plumbing fixtures, never a benchmark):

```bash
uv run python -m agent.voice --backend fake --transport wav --script agent/voice/fixtures/session_ru.yaml --no-crm --lang ru --out /tmp/agent.wav
```

The call language is set once, before the agent's first word, and stays fixed (owner decision
2026-10-04). `--lang auto` (the default) asks the CRM for the caller's lead (`--caller-number
+998...`): the site language they used, Uzbek for an unknown number. `--lang ru` / `--lang uz`
forces it. Until the Uzbek language pack and models exist, an Uzbek call greets in Uzbek, says
the fixed "not yet available" line and takes a callback number.

`python -m agent.voice segment file.wav` prints the VAD segments of a file. Environment
knobs: `VOICE_STT_MODEL` (tiny/base/small/medium), `VOICE_TTS_VOICE`
(`ru_RU-denis-medium` | `ru_RU-dmitri-medium`), `VOICE_STT_PARTIAL_S` (streaming
partials interval, 0 = off).

Voice tests run on the fake LLM, a scripted STT and a tone TTS — no model, ~1.5 min
because barge-in is measured in real time:

```bash
uv run pytest agent/tests/voice
```

The automated session with the real CPU models is opt-in (downloads < 1 GB):

```bash
VOICE_MODELS=1 uv run pytest agent/tests/voice/test_real_models.py -s
```

### Uzbek text status in the KB

`KBEntry.uz_status` (`missing` | `draft` | `approved`) gates the Uzbek path: only
approved Uzbek texts are searched, counted or spoken. In admin the KB list has an
«Статус узбекского текста» filter and an admin-only action «Утвердить узбекский текст»
(consultants do not see it). No translation is drafted by the code.

## Phase 3b-1: the consultant CRM UI

`crm-ui/` is the work tool for the client's reviewers and the consultants: the KB
review screen (filters, Uzbek draft editor, approvals with an audit trail, keyboard
previous/next) and the calls screens (filters, audio player, transcript with KB links
and per-stage latencies). Russian UI strings live in `crm-ui/src/i18n/ru.json`; the
Uzbek catalogue is added there later. It talks to the session-authenticated
`/api/ui/` ([docs/API.md](docs/API.md), "CRM UI API"); roles are the Phase 3a groups.

With the compose stack up it is already running on http://localhost:8080/ (the
`crm-ui` service: nginx serving the build and proxying `/api` to the CRM). Log in
with the demo users: `consultant` can save Uzbek drafts, `admin` can also approve
Uzbek and Russian texts and clear the review flag.

Development server (hot reload, `/api` proxied to the CRM on `CRM_PROXY_TARGET`,
default `http://localhost:8010`):

```bash
cd crm-ui && npm install && npm run dev
```

Component tests (Vitest + Testing Library, no backend) and type check:

```bash
cd crm-ui && npm test && npm run typecheck
```

End-to-end smoke on the compose stack (Playwright, Chromium; once: `npm run
e2e:install`). It logs in as consultant, saves an Uzbek draft on `E2E_ENTRY`
(default Q3), approves it as admin, checks the list, opens `E2E_CALL` (default #6),
plays the recording when there is one, follows a KB link, and restores the entry's
Uzbek text at the end:

```bash
cd crm-ui && E2E_CONSULTANT_PASSWORD=<DEMO_CONSULTANT_PASSWORD> E2E_ADMIN_PASSWORD=<DEMO_ADMIN_PASSWORD> E2E_BASE_URL=http://localhost:8080 E2E_CALL=9 npm run e2e
```

The same run includes `e2e/mobile.spec.ts`: at 390×844, light and dark, it logs in through
the API and checks that login, the KB list, one entry, the calls list and one call page never
scroll sideways (compared with the page's own layout width). `E2E_SHOTS_DIR` sets where the
full-page screenshots go. Phone breakpoints: `src/lib/media.ts` and `src/responsive.css`.

After changing `crm-ui/` rebuild the container: `docker compose -f
infra/docker-compose.yml up -d --build crm-ui`.

The CRM API permission tests for the UI endpoints run with the rest of the Python
suite (`uv run pytest crm`).

## Phase 3b-2a: the MegaFertil website

`web/` is the public site from the client TZ (`TZ/TZ.txt`): Uzbek by default, Russian
under `/ru/…`, server-rendered by a small Hono server (Vike) that reads the CRM's public
API and proxies `/api/public/*` and `/media/*` — nothing else of the CRM is reachable
from the site's origin. Pages: home, `/megafertil` (TZ §7 items 1–15, only what the
client approved or uploaded), `/test` (the 15-question free test, verdict from
`agent/rules` through the CRM), `/consultation` (callback), `/order`, `/faq`,
`/articles` and `/articles/<slug>`; `sitemap.xml`, `robots.txt`, JSON-LD, hreflang.

With the compose stack up it runs on http://localhost:8081/ (service `web`,
`WEB_PORT`). The CRM side lives in `crm/website/` (models, admin, `/api/public/`,
the test definition `crm/website/test_definition.yaml`); the admin is the back office
for product sections, packs and prices, FAQ, articles, reviews, orders, the funnel
report and the test definition approval.

Demo content from the client's own KB (verbatim answers; nothing invented) — sections,
two packs without prices, FAQ, the delivery line. `--approve` publishes them (the
"how to take" section stays unapproved: the KB contradicts itself on the daily dose,
the client must state the regimen). The free test is served unapproved only while
`WEBSITE_TEST_PREVIEW=1` is set in `infra/.env`:

```bash
docker compose -f infra/docker-compose.yml exec crm python manage.py seed_website_demo --approve
```

A new version of the free test (`crm/website/test_definition.yaml` with a higher `version:`) reaches the database as an unapproved draft. The public site keeps serving the newest approved version until the client approves the new one in admin (Сайт → Определения теста). `WEBSITE_TEST_PREVIEW=1` shows the draft before that. The command is idempotent: it does nothing when a row already holds this exact text, and it refuses a changed file whose version is not above every stored one:

```bash
docker compose -f infra/docker-compose.yml exec crm python manage.py load_test_definition
```

Audience branching (`show_if`) is filled in only from the client-signed table in `docs/TEST_BRANCHING_TABLE.md`.

To check that the admin content sections reach the site, add one labelled example each
(«Namuna» / «Пример»: an article, a review that says it is a sample, a FAQ entry and a
product photo). The command prints where each one shows up in uz and ru, and which KB
entries to approve in Uzbek. It never fills in prices, the phone or the Telegram handle.
Remove the examples before the site goes public:

```bash
docker compose -f infra/docker-compose.yml exec crm python manage.py seed_demo_content --site-url http://localhost:8081
docker compose -f infra/docker-compose.yml exec crm python manage.py seed_demo_content --remove
```

The admin funnel page (`/admin/website/funnelevent/`, «Воронка») reports on a period: the period links (today, 7 days, 30 days, all; default 30 days) or a date range (`?from=YYYY-MM-DD&to=YYYY-MM-DD`, whole Tashkent days, both included; a date it cannot read falls back to the period and the page says so). It shows the counters, conversion by step, the average cheque and repeat purchases, top pages, landing pages and exit pages. It also lists the recent test sessions and visits, each linked to its record. The metric definitions are in `docs/DECISIONS.md` (B4-1).

Development server (hot reload, `/api` proxied to the CRM on `CRM_PROXY_TARGET`,
default `http://localhost:8010`):

```bash
cd web && npm install && npm run dev
```

Unit tests (Vitest + Testing Library: wizard, order form, attribution, SEO) and
the type check:

```bash
cd web && npm test && npm run typecheck
```

Playwright on the compose stack, phone viewport (once: `npx playwright install
chromium`). `test-flow` and `order-flow` need no credentials and leave synthetic
leads (`+998900000001`); `smoke.spec.ts` is the CLAUDE.md §11 acceptance chain — utm
link → test → Ha → contact → Lead with `test_done`, answers, result and utm → order →
Order → an article and a FAQ entry created in the admin appear in uz and ru → private
APIs 404 on the site → no token in the bundle — and checks the CRM as admin:

```bash
cd web && E2E_ADMIN_PASSWORD=<DEMO_ADMIN_PASSWORD> npm run e2e
```

Themes: light and dark on all three surfaces. Each follows the operating system until
someone picks a theme — the site with the sun/moon button in the header (a `theme` cookie,
so the server renders the right theme with no flash), the consultant UI with the button in
the top bar (`localStorage`), the admin through the palette icon in the navbar
(jazzmin, Light / Dark / Auto). `node web/scripts/shots.mjs <label> dark` captures every
page in the dark scheme.

Motion: `web/src/motion/` (provider, tokens, `Reveal`/`RevealItem`, `HeroPhoto`, `Counter`,
`CheckDraw`, `PageEnter`) — Motion via `LazyMotion`, `m.*` components only; the OS
reduced-motion setting is honoured through `MotionConfig`. Server HTML is always fully
visible; a Playwright check with `reducedMotion: "reduce"` and `"no-preference"` is the
smoke for it. Hero crops come from `python web/scripts/images.py` (4:3 / 1:1 variants).
Fonts: Piazzolla (display) and Onest (text) are built into `web/src/fonts/` by
`python web/scripts/fonts.py` (fontTools + brotli on the dev machine; the
`@fontsource-variable` packages are devDependencies and the source). Re-run it after a
copy change to refresh the fallback metrics it prints for `web/src/fonts.css`.
Lighthouse: `node web/scripts/lighthouse.mjs <label>` (mobile, against 127.0.0.1, reports
in `web/e2e-shots/lighthouse/<label>/`).
Screenshots of the runs land in `web/e2e-shots/` (gitignored); `node web/scripts/shots.mjs
<label>` captures every page at phone and desktop size in both languages (plus the CRM
UI and admin when `E2E_ADMIN_PASSWORD` is set) for before/after comparisons
(`docs/DESIGN_AUDIT.md`). The product story blocks (how it works, components,
comparison, audience, course, safety) are seeded by `seed_website_demo` and approved
per block in the admin; `couples` and `dose` wait for the client. Lighthouse (mobile,
simulated slow 4G) on `/` and `/megafertil` scored 92 / 94 performance and 100 for
accessibility, best practices and SEO on 2026-09-20 (`docs/DECISIONS.md`); re-run
with `npx lighthouse http://localhost:8081/ --form-factor=mobile` (on this laptop
`chrome-launcher` cannot spawn Chrome — point Lighthouse at a Chromium started with
`--remote-debugging-port=9222` and pass `--port=9222`).

Type and palette specimens for the redesign decisions (plan R1, `docs/DESIGN_AUDIT.md` 13.9). Install the candidate faces into a scratch folder, never into `web/`: `npm install --prefix <scratch>/fonts @fontsource/geologica @fontsource/wix-madefor-display`. Then, with the stack up, run `node web/scripts/specimen.mjs <scratch>/fonts`. The stack is needed because the script reads one KB paragraph from `E2E_BASE_URL` (default http://127.0.0.1:8081). It writes these files to `web/e2e-shots/redesign-proposal/`: one HTML page per display face and a comparison page, their PNGs at 390 and 1280 wide in light and dark, and `specimen-check.md` with the glyph check and the WCAG contrast table.

After changing `web/` rebuild the container: `docker compose -f
infra/docker-compose.yml up -d --build web`. Product photo variants and the Open Graph
image are regenerated with `uv run python web/scripts/images.py`.

Still open from the TZ (CLAUDE.md §13.7): prices and delivery terms (packs show "price
on request"), the brand spelling on the site, the payment provider (3b-2b), the
client's sign-off on the test definition and the product sections, and the Uzbek copy
(every `uz` string is a draft for native review).

Layout guard (plan Q0): a second Playwright project, `layout`. It is read-only: it answers the funnel beacons itself and submits nothing, so it can run against the live stack at any time. It covers every public page in uz and ru, light and dark, at 360 / 390 / 1280 / 1440. Checks that fail on purpose right now are `test.fixme`, named with the plan step that fixes them.

```bash
cd web && npx playwright test --project=layout
cd web && LAYOUT_RUN_FIXME=1 npx playwright test --project=layout --grep "desktop-nav"   # also run a step's known failures
```

`npm run e2e` runs both projects; `--project=e2e` runs only the flows. The preservation contract is `web/e2e/fixtures/frozen.json` (routes, nav, anchors, form field names, data-testids, funnel events, wordmark, legal copy), checked by `npm test`. Change it only together with an owner-approved `docs/DECISIONS.md` line. The performance baseline for later steps is `web/e2e-shots/baseline.json` (gitignored; Lighthouse from `node web/scripts/lighthouse.mjs q0-baseline`).

Hero without JavaScript (plan HERO-SSR): the hero lead, the CTA row and the product facts are in the server HTML at full opacity; the stagger plays only after a client-side navigation (`heroInitial` in `web/src/motion/tokens.ts`). The read-only check, which sends no rows (the no-JS tests run no scripts; the navigation test answers non-GET API calls in the browser):

```bash
cd web && npx playwright test --project e2e -g hero
```

Performance guard (plan SEO-1, built on the Q0 baseline). `node web/scripts/baseline.mjs` runs `web/scripts/lighthouse.mjs` (label `compare`) against `E2E_BASE_URL` (default http://127.0.0.1:8081). It also measures critical JS the way Q0 did: every `<script src>` and `<link rel=modulepreload>` .js in the server HTML, gzip level 9. It compares both with `web/e2e-shots/baseline.json`.

Exit codes:
- 1: a Lighthouse category score of home or megafertil is below its baseline score, or the gzip critical JS of `/`, `/ru`, `/megafertil` or `/ru/megafertil` grew more than 5 %.
- 1 also when a measured page is not a 200 HTML page with scripts, a script does not load, a report is for another URL, or the critical JS halved (a broken page must not read as a smaller bundle).
- 2: a usage error, or there is no baseline file.

`web/e2e-shots/baseline.json` is tracked in git (an exception in `web/.gitignore`); the rest of `web/e2e-shots/` is not.

Options:
- `--run <label>` compares an existing run in `web/e2e-shots/lighthouse/<label>/` instead of starting Lighthouse.
- `--record` rewrites the baseline. That is a deliberate re-baseline and needs a `docs/DECISIONS.md` line.

The measured pages send their page_view beacons to whatever CRM the site proxies to, so when no rows may land, measure your own production build (`cd web && npx vike build && PORT=5182 node dist/server/index.mjs`) with its CRM calls going through a read-only proxy rather than the live stack.

```bash
E2E_BASE_URL=http://127.0.0.1:5182 node web/scripts/baseline.mjs   # Lighthouse + compare
node web/scripts/baseline.mjs --run q0-baseline                      # compare an existing run
```

Icons (plan SEO-1): `node web/scripts/icons.mjs` renders `web/public/favicon.svg` with Playwright's Chromium into three files. Re-run it after changing the mark:
- `favicon.ico`: 16/32/48 px.
- `apple-touch-icon.png`: 180 px, full bleed.
- `logo-512.png`: the Organization logo in the JSON-LD.

The SEO asset checks are GET-only, so they are safe against any server:

```bash
cd web && npx playwright test --project=e2e --grep "GET only"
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

Documented step by step in [bench/README.md](bench/README.md). Phone recordings go
through `uv run python -m bench.prepare_recordings` (match, convert, quality report —
`bench/RECORDING_PROTOCOL.md`), usable files are copied to `bench/audio/clean/` or
`phone/`. The STT candidates run on this laptop's CPU too (the first, preliminary pass
in `bench/REPORT.md` was made that way):

```bash
uv sync --extra bench --extra crm --extra agent --extra voice --extra stt
```

```bash
uv run python -m bench.stt.convert rubaistt_v2_medium --quantization int8 && uv run python -m bench.stt.run --backend faster_whisper --condition clean --device cpu --compute-type int8 && uv run python -m bench.report
```

The listening test: `uv run python -m bench.tts.run --candidate piper_ru_denis piper_ru_dmitri --device cpu`, then `uv run python -m bench.tts.blind --lang ru` — give the listeners `bench/results/tts/listening_ru/` without `key.csv`, collect the `sheet.csv`, and `--unblind`.
The GPU container for the full run is behind a compose profile:

```bash
docker compose -f infra/docker-compose.yml --profile bench run --rm bench
```

## Working rules (short form)

- Build order above; the owner signs off each phase's "done" before the next starts.
- No model is used before its license is recorded in `bench/LICENSES.md` with a link.
- Every model/threshold/design decision gets a line in `docs/DECISIONS.md`.
- Routing and medical rules are data (`agent/rules/routing.yaml`), never prompts,
  never invented by the developer or the LLM.
