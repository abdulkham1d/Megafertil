# CLAUDE.md — Mega Fertil website + Django admin

Read this entire file before doing any task in this repo. It is the contract for
how this project is built. When something here conflicts with what seems easier,
this file wins. When something is unclear, ask the owner — do not assume.

Owner: Abdulkhamid (solo developer, Tashkent). Client: Perfect Pharma (product:
Mega Fertil Premium, a fertility nutraceutical — NOT a drug, NOT hormonal).

**Scope change, 2026-10-15 (owner):** the project is the public website and its Django
admin, nothing else. The voice agent (Pipecat pipeline, speech models, telephony), the
planned AI chat, the React consultant UI and the Phase 0 benchmark were removed. The
last commit that had them is the git tag `before-website-only`. Do not rebuild any of
it without a new owner decision.

---

## 1. What we are building

**A. The public website** (`web/`, Vike SSR on Hono): Uzbek (default) and Russian;
mobile-first, premium/medical design; the free 15-question test (data-driven, client
approved) whose result is a next step, never a diagnosis; an order form; a content
centre and FAQ edited in the admin; a trust block from client documents only; funnel
events and utm attribution; SEO (sitemap, hreflang, JSON-LD). Brief: `TZ/TZ.txt`.

**B. The Django admin** (`crm/`, jazzmin skin, Russian): leads with their pipeline
(`new → test_done → qualified → manager_contacted → order_placed → paid → delivered →
repeat`), orders, test submissions, the funnel report, website content (product, blocks,
FAQ, articles, reviews, prices), the free-test definition and its approval, the
knowledge base with Russian and Uzbek approval actions, users and roles (`admin`,
`consultant`), and an action log.

Everything runs on our own servers in Uzbekistan. No external AI APIs and no
third-party analytics or telemetry at runtime.

---

## 2. Non-negotiable rules (each one enforced in code and covered by tests)

1. **The free test's verdict is deterministic.** It comes only from the routing table in
   `agent/rules/routing.yaml` evaluated by `agent/rules/routing.py` (section 7); no code
   or text elsewhere decides medical fit. The routing files are pinned by sha256 in
   `crm/website/tests/test_branching.py`; change them only with a `docs/DECISIONS.md` line.
2. **Hard-stop list (section 7):** a hard-stop result shows the specialist line and a
   callback request; no product pitch and no product link after it.
3. **Never invent numbers, percentages, guarantees or clinical claims.** KB entries with
   `needs_review=true` (section 9) and risk-tier-3 claims the client has not approved are
   never shown on the site (`crm/website/public_content.py`, tested in
   `test_public_claims.py`). Editing an approved text voids its approval.
4. **No promise of a result.** Results are phrased as the specialists' recommendation, and
   every product result carries the KB's own no-guarantee line (Q9); without it in that
   language the result offers a consultation instead of an order.
5. **Question budget:** the test counts as 15 questions (`QUESTIONS_ASKED`); a route that
   cannot fire escalates to a person. Audience branching (`show_if`) stays empty until the
   client signs the table in `docs/TEST_BRANCHING_TABLE.md`.
6. **Never write a routing or medical rule from your own knowledge.** If the KB or this
   file does not cover a case, ask the owner.
7. **Bilingual, no mixing.** All site copy exists in `uz` and `ru`. An Uzbek page shows
   only Uzbek text (a text without an approved Uzbek version is left out, never shown in
   Russian). No machine translation of KB text, ever; only `uz_status = approved` Uzbek
   KB text is shown.
8. **No KB reference numbers (Q72) on the public site**; they stay in the admin.
9. **Data stays in-country.** Database and uploads are local (PostgreSQL, MinIO); no
   third-party scripts, pixels or analytics.
10. **The free test definition is client data**: unapproved until the client signs it
    off in the admin; the public site serves the newest approved definition.

---

## 3. Architecture

```
Browser ──► web (Vike SSR, Hono, :8081) ──► /api/public (Django Ninja, rate-limited)
                                   └─────► /media (MinIO site-media via Django)
Owner / consultant ──► Django admin (:8000, jazzmin) ──► PostgreSQL (pgvector image)
Celery worker (Redis) ── manager notifications      MinIO ── uploaded media
backup service ── nightly pg_dump + media mirror + restore check
```

`agent/` holds only the routing engine and the intake-facts schema that
`crm/website/testing.py` imports; the CRM image copies exactly those files.

---

## 4. Stack

| Layer | Choice |
|---|---|
| Backend | Django 5.2 + Django Ninja, PostgreSQL (the `pgvector/pgvector:pg16` image: the KB table keeps its vector column, unused), Redis + Celery, MinIO |
| Admin | Django admin with django-jazzmin (AdminLTE skin), Russian locale |
| Website | `web/`: Vike (React + TypeScript + Vite, SSG + SSR) on a Hono server, Tailwind v4, Phosphor icons for functional glyphs only, Piazzolla + Onest self-hosted, light and dark themes (cookie rendered server-side), Motion (`motion/react`, LazyMotion, `m.*` only), i18next uz/ru, Vitest + Playwright |
| Infra | Docker Compose (`infra/docker-compose.yml`): db, redis, minio, crm, worker, web, backup |
| Tooling | Python 3.11+, `uv`, `ruff`, `pytest`, Pydantic v2; TypeScript strict |

Every dependency must allow commercial use; record the licence in `docs/DECISIONS.md`
when adding one.

---

## 5. Repository layout

```
/web          the public website (pages/, src/, server/, e2e/)
/crm          the Django project (apps: core, leads, kb, website; config/)
/agent        routing table + hard-stops + intake-facts schema + their tests (rule 1)
/kb           client PDFs in kb/source/ (never edited by hand), ingest reports, entries.json
/TZ           the client's brief for the website
/plans        the finish plan (plans/megafertil-finish.md; its voice and chat waves are void)
/infra        docker-compose.yml, Dockerfiles, backup scripts, .env.example
/docs         DECISIONS.md (every design choice + evidence), CHANGELOG.md, API.md, DESIGN_AUDIT.md
```

---

## 7. Routing rules and hard-stops (from the client's KB — implement as data)

`agent/rules/routing.yaml` — first matching rule wins, top to bottom.

**Overlap rule (owner decision 2026-09-18, client to confirm):** a condition that
appears in the hard-stop list appears in no routing row. Hard-stops always win
(priority 1), so a row repeating one could never fire. The former row 3 (blocked
tubes / adhesions · severe endometriosis · AMH < 0.2 → reproductologist) was deleted
and azoospermia / acute pain were removed from row 2; those callers get
`ESCALATE_HUMAN` with the specialist named (below).

| Priority | Condition (from intake schema) | Verdict | KB source |
|---|---|---|---|
| 1 | HARD-STOP triggered (below) | ESCALATE_HUMAN | specialist line by hint: Q77 / Q78 / Q43 |
| 2 | varicocele grade 2–3 | ROUTE_ANDROLOGIST | Q77 |
| 3 | established female diagnosis, OR trying > 24 months | ROUTE_REPRODUCTOLOGIST | Q106 |
| 4 | trying > 12 months (or > 6 months if woman ≥ 35) and no tests done | ROUTE_DOCTOR_AND_PRODUCT | Q40, Q82 |
| 5 | pregravid prep · idiopathic infertility · reduced sperm quality · IVF prep | RECOMMEND_PRODUCT | Q79 |
| 6 | intake incomplete after 10 questions | ESCALATE_HUMAN | Q43 |

**Hard-stops** (no pitch; specialist line; same-day callback). Each carries a
`specialist_hint` — `andrologist` | `reproductologist` | `none` — and the escalation
line names that specialist (Q77 for the andrologist, Q78 for the reproductologist,
Q43 "profile specialist" for none) *before* promising the same-day callback:

| Hard-stop | KB | specialist_hint |
|---|---|---|
| azoospermia | Q345, Q77 | andrologist |
| tubal blockage / adhesions | Q78, Q350 | reproductologist |
| AMH < 0.2 | Q78 | reproductologist |
| severe endometriosis | Q78 | reproductologist |
| any acute pain | Q43 | none — Q77 lists acute pain under the andrologist, but the intake never asks whose pain it is (owner decision, client to confirm) |
| caller is currently pregnant | Q67, Q526 | none (refer to her doctor) |
| caller under 18 | Q523 | none |
| caller mentions a serious / complex disease | Q43 | none |

**Proposed hard-stops — CLIENT MUST CONFIRM before Phase 1 ends:**
- recurrent miscarriage (≥ 2) or missed pregnancy in history
  (KB entries Q148, Q193, Q232, Q456, Q472 currently pitch the product here;
  recommendation is to escalate instead — the client decides, in writing).
  In `routing.yaml` with `enabled: false`, hint `reproductologist`.

Rules are data. Adding or changing a rule = editing the YAML + adding a test
case + a line in `docs/DECISIONS.md`. Never encode a routing rule in a prompt.

---

---

## 9. Knowledge base

Source: `kb/source/Мега_фертил_624.pdf` (Russian, 624 entries, **9 sections** —
ingest detects them from the `##` headers; see `kb/INGEST_REPORT.md`).
The client's Uzbek translation exists: `kb/source/Mega_Fertil_624_savol_javob_UZ.pdf`
(624 entries, same numbering and sections; received 2026-09-22). `manage.py ingest_kb_uz`
loads it into `question_uz` / `answer_uz` as **drafts** — the owner reviews and approves
entries in the consultant UI, and only `uz_status = approved` is ever shown.
Never machine-translate, never translate at runtime.

`KBEntry` fields: `number, section, question_ru, answer_ru, question_uz,
answer_uz, risk_tier, needs_review, approved_by, approved_at, active`.

`risk_tier` (set on ingest, editable in admin):
- 1 — factual (dosage, ingredients, storage, ordering, delivery)
- 2 — situational / emotional (long infertility history, age, "is there hope")
- 3 — clinical claims (guarantees, percentages, protection from defects)

**`needs_review=true` on ingest** (not shown until the client approves each):
Q65, Q112, Q193, Q233, Q348, Q381, Q399 — guarantee language or specific
success percentages; Q233 also lists cleft lip/palate as neural tube defects,
which is factually wrong. These contradict Q9 (no honest specialist gives a
100% guarantee). Surface this list to the client as a written decision.


---

---

## 10. Data model (Django)

- `Lead` — name, phone, source, language, status, assigned_to, created_at, plus region,
  district, sex, age, interest, session_id, utm_*, referrer, landing_path. **One lead per
  person**: the website resolves by test session, then by phone, then creates.
- Website (`crm/website/`): `Visit`, `FunnelEvent`, `TestDefinition` (YAML, client-approved),
  `TestSubmission` (answers, intake facts, verdict from `agent/rules`), `Order` (variant,
  quantity, price snapshot, delivery, manual status), content: `SiteSettings`,
  `Product` / `ProductSection` / `ProductBlock` (per-block approval) / `ProductVariant` /
  `ProductMedia`, `FAQ`, `Article`, `Review` (`verified` gate). Uploads: MinIO bucket
  `site-media` via `core.storage.MinioMediaStorage`, served at `/media/<key>`.
- `KBEntry` — number, section, question and answer in ru and uz, risk_tier, needs_review,
  approval fields, `uz_status`; every review action writes a `KBReviewEvent`.
- The tables of the removed voice agent (`calls_*`, `escalations_*`) may still exist in an
  old database; nothing reads them. Drop them only with the owner's OK.

---

## 11. Working agreements for Claude Code

- Ask before adding a runtime dependency or a service, and before any change to the
  routing files (rule 1) or to the free-test definition (rule 10).
- Every change ends with: passing tests (`uv run pytest`, `cd web && npm test &&
  npm run typecheck`, the Playwright layout project), `ruff`, a line in
  `docs/CHANGELOG.md`, and a line in `docs/DECISIONS.md` for every design or threshold
  choice with its evidence.
- Python 3.11+, `uv`, `ruff`, `pytest`. TypeScript strict. Everything runs under Docker
  Compose. No secrets in the repo (`infra/.env.example` only). Code and comments in
  English; all user-facing strings in `uz` and `ru` via i18n.
- Keep site copy plain and short. The client's texts stay word for word.

---

## 12. Open decisions — ask the owner, do not assume

1. Client sign-off on the `needs_review` entries (section 9), on the proposed
   recurrent-miscarriage hard-stop (section 7) and on the audience table for the test.
2. Payment provider (Payme / Click / Uzum?); orders are confirmed by hand until then.
3. Brand spelling on the site (packaging says "Mega Fertile Premium", TZ says "MegaFertil"),
   prices and delivery terms.
4. The daily dose (the KB contradicts itself: Q72 / Q511 / Q515) and the redesign
   decisions D8 to D16 in `plans/megafertil-finish.md`.
5. Data retention rules for personal data the site collects (leads, test answers).
