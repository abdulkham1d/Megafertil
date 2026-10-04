# CLAUDE.md — Mega Fertil Voice Consultation Agent + Mini CRM

Read this entire file before doing any task in this repo. It is the contract for
how this project is built. When something here conflicts with what seems easier,
this file wins. When something is unclear, ask the owner — do not assume.

Owner: Abdulkhamid (solo developer, Tashkent). Client: Perfect Pharma (product:
Mega Fertil Premium, a fertility nutraceutical — NOT a drug, NOT hormonal).

---

## 1. What we are building

Two deliverables:

**A. Voice agent on a +998 phone number** that:
- handles inbound calls and (later) outbound calls
- speaks Uzbek and Russian as two agents with one shared brain (owner decision 2026-10-04):
  the call language is set once, before the first word — the lead's language from the CRM
  (the site language the person used when leaving their number), and **Uzbek** for an unknown
  number — and stays fixed for the call. No per-utterance language switching; Russian medical
  terms inside Uzbek speech (спермограмма, АМГ) must still be understood. The rules, KB, CRM and
  recordings are shared; only STT, TTS and phrases are per language
- runs the client's "initial consultation": learns the caller's situation with
  a short set of factual questions, applies the client's routing rules, and
  tells the caller whether the recommendation is Mega Fertil, a doctor, or both
- answers product questions strictly from the client's approved Q&A bank
  (624 entries, Russian source PDF in `kb/source/`)
- records every call; audio + transcript land in the CRM automatically
- serves several callers at once

**B. Mini CRM inside the landing page** (Django admin + API + React front):
leads from the site form, call records, recordings, transcripts, outcomes,
escalations.

Everything runs on our own servers in Uzbekistan. No external AI APIs at
runtime. Open-weight models only, with commercial-use licenses.

---

## 2. Non-negotiable rules (each one must be enforced in code and covered by tests)

1. **The LLM never decides medical fit.** Routing (doctor vs product vs human)
   is deterministic Python in `agent/rules/routing.py`, driven by a data table.
   The LLM's only jobs: (a) classify caller intent, (b) extract intake facts
   into a schema, (c) rephrase an approved KB answer naturally. Nothing else.
2. **Every spoken answer traces to a KB entry.** Each agent turn logs
   `kb_entry_id`. If there is no entry, the agent does not answer the question —
   it escalates.
3. **Hard-stop list (section 7):** if triggered, the agent stops selling,
   says the specialist line, captures a callback, logs `ESCALATE_HUMAN`.
   No product pitch after a hard-stop, even if the caller asks.
4. **Low retrieval confidence → clarify, then escalate.** Never guess.
   Thresholds in section 8.
5. **Off-topic → one redirect phrase → back to the current state.** After 3
   consecutive off-topic turns, offer a callback and close politely.
6. **AI disclosure in the opening line**, in the caller's language. Always.
7. **Never invent numbers, percentages, guarantees, or clinical claims.**
   KB entries marked `needs_review=true` are never spoken until the client
   approves them in the admin. List in section 9.
8. **The agent never says "this will work for you" / "you will get pregnant".**
   Verdicts are phrased as the specialists' recommendation, and every
   `RECOMMEND_PRODUCT` close includes the KB's own no-guarantee line (Q9).
9. **Recording starts when the call is answered, stops at hang-up**, and the
   Call record is created in the CRM without any manual step.
10. **Question budget:** minimum 4, maximum 10 intake questions. If the rules
    cannot fire after 10, escalate to a human. Do not loop.
11. **Bilingual from day one.** KB, prompts, redirect phrases, UI strings —
    all in `uz` and `ru`. No runtime machine translation of KB answers.
12. **Data stays in-country.** Recordings in local object storage (MinIO),
    DB local. No third-party analytics or telemetry.

---

## 3. Architecture

```
Caller ──SIP trunk (Phase 4; SIM is single-call, dev uses mic/WebRTC)──┐
                                                                        ▼
 Pipecat pipeline (one worker process per call)
   VAD (Silero) → STT (streaming, faster-whisper, Uzbek fine-tune)
   → per-utterance language ID → Dialogue Controller (state machine)
        ├─ intent classify (LLM, constrained JSON)
        ├─ intake extraction (LLM → Pydantic schema)
        ├─ rules engine (pure Python, data table)     ← decides routing
        ├─ RAG retrieval (pgvector, question↔question, hybrid BM25)
        └─ rephrase (LLM, grounded on ONE approved KB entry; opt-in, off by default — §8)
   → TTS (uz / ru engine by language) → caller
   → Recorder + turn logger ──► Django CRM (Postgres) via internal API
                                        ▲
 Landing page (React) → lead form ──────┘
```

Latency budget (end of caller speech → first agent audio):
target p50 ≤ 800 ms, hard ceiling p95 ≤ 1500 ms. Break-down guide:
VAD end-of-turn ~200 · STT final ~200 · rules+retrieval ~50 ·
LLM first token ~150 · TTS first chunk ~200. Instrument every stage.
These targets are a **Phase 2b (GPU)** requirement; Phase 2a builds the loop on CPU
and records the "before GPU" numbers per stage (`docs/DECISIONS.md`).

---

## 4. Stack

| Layer | Choice | Status |
|---|---|---|
| Orchestration | Pipecat (Python) | fixed |
| Telephony | SIP trunk → LiveKit SIP or FreeSWITCH bridge into Pipecat | Phase 4, blocked (see §13) |
| VAD | `snakers4/silero-vad` (MIT) | fixed |
| STT (uz, primary candidate) | `islomov/rubaistt_v2_medium` — Whisper-medium fine-tune, Apache-2.0, ~17% WER on its own test set, Tashkent-dialect data; run via faster-whisper/CTranslate2 | verify on PHONE audio in Phase 0 |
| STT (uz/ru mixed, candidate) | `OvozifyLabs/whisper-small-uz-v1` — trained for uz+ru+en mixed speech | benchmark against the above |
| STT (ru fallback) | `openai/whisper-large-v3-turbo`, selected by language ID, only if the Uzbek fine-tune degrades Russian. Phase 2a runs `small` (MIT) on CPU via faster-whisper with a domain `initial_prompt` | measure in Phase 0 |
| LLM | Newest **Qwen3-generation** instruct model, ~8B, INT4/AWQ, served by vLLM. (Research suggested Qwen2.5-7B — that is a 2024 model; do not use it.) | check latest release when starting |
| Embeddings | ONE multilingual model for both languages: `intfloat/multilingual-e5-large` or `BAAI/bge-m3`. Do **not** split into a Uzbek model + a Russian model — that creates two vector spaces and breaks cross-lingual retrieval. | fixed |
| Vector store | PostgreSQL + pgvector (+ BM25 via `pg_search` or tsvector) | fixed |
| TTS (uz, candidates) | `aisha-org/navoiy-tts` (CosyVoice2-0.5B fine-tune, streaming-capable engine, has a uz number/date normalizer) · `uzlm/sayro-tts-1.7B` (Qwen3-TTS fine-tune; gated, premium is commercial) · `Saidakmal02/Uzbek_TTS` (exists; specs and license unverified) · `facebook/mms-tts-uzb` (works, robotic — last resort) | Phase 0 listening test + license check |
| TTS (ru, candidates) | Qwen3-TTS base (check Russian support + license) · Chatterbox Multilingual (check Russian + license) · Piper ru voices (CC0 `denis` / `dmitri`; runtime piper-tts 1.x is GPL-3.0, server-side only — used by Phase 2a on CPU) | Phase 0 |
| Backend | Django 5 + Django Ninja, PostgreSQL, Redis, Celery | fixed |
| Storage | MinIO (S3-compatible, self-hosted) for recordings | fixed |
| Frontend | React + TypeScript + Vite. Consultant CRM UI in `crm-ui/` (Phase 3b-1: react-router, TanStack Query, i18next; Vitest + Testing Library, Playwright smoke). Public website in `web/` (Phase 3b-2a: Vike SSG + SSR with a Hono server, Tailwind v4, Phosphor icons for functional glyphs only, Piazzolla + Onest self-hosted subsets; light and dark themes (tokens re-valued in `styles.css`; the choice is a cookie rendered server-side as `<html data-theme>`, OS preference otherwise); Motion (`motion/react`, LazyMotion + lazy `domAnimation`, `m.*` only, reduced-motion via `MotionConfig`) for entrances, reveals and disclosures — owner decision 2026-09-21; i18next uz/ru; Vitest + Playwright) | 3b-1 built, 3b-2a built |
| Infra | Docker Compose; single 24 GB GPU box to start | fixed |

**License trap:** several popular TTS weights are non-commercial or restricted
(XTTS-v2, Fish Speech, F5-TTS base weights — verify each). Every model in this
repo must have its license recorded in `bench/LICENSES.md` with a link before
it is used. "Open source on GitHub" is not the same as "commercial use allowed".

---

## 5. Repository layout

```
/agent        Pipecat pipeline, dialogue state machine, intent/extract prompts
/agent/rules  routing table (YAML) + routing.py + hard_stops.py + tests
/kb           PDF ingestion → structured entries, translations, embeddings
/kb/source    original client PDF(s) — never edited by hand
/crm          Django project (apps: leads, calls, kb, escalations)
/crm-ui       React consultant CRM UI (Phase 3b-1): src/, e2e/, served by nginx in compose
/web          MegaFertil public website (Phase 3b-2a): Vike (React + TS + Vite, SSG + SSR), pages/, server/, e2e/
/TZ           the client's brief for the website (TZ.txt, 2026-09-20)
/plans        blueprints for multi-session work (plans/megafertil-website-3b-2a.md)
/bench        Phase 0 benchmark harness, REPORT.md, LICENSES.md
/infra        docker-compose.yml, model download scripts, .env.example
/docs         DECISIONS.md (every model/threshold choice + evidence), CHANGELOG.md
```

---

## 6. Conversation flow (state machine)

```
GREETING          AI disclosure + "how can I help" (uz/ru by first utterance)
   ↓
LISTEN            open question; caller describes situation freely
   ↓
INTAKE            collect routing facts (section 6.1); 4–10 questions; one at a time
   ↓
RULES             routing.py fires on the intake schema → exactly one verdict
   ├─ ROUTE_ANDROLOGIST
   ├─ ROUTE_REPRODUCTOLOGIST
   ├─ RECOMMEND_PRODUCT
   ├─ ROUTE_DOCTOR_AND_PRODUCT   (doctor stated first, product as support — Q82)
   └─ ESCALATE_HUMAN            (hard-stop, or rules cannot fire)
   ↓
QA                caller asks product questions → RAG → grounded rephrase
   ↓
CLOSE             order / callback / consultation booking / goodbye
```

Every state transition is logged with timestamp. `request_human` intent is
honoured from any state. `goodbye` intent closes politely from any state.

### 6.1 Intake facts (factual routing questions — NOT symptom diagnosis)

Ask only these, in natural conversational wording, one per turn, skipping any
the caller already volunteered:

- who is planning: the woman, the man, or both
- age(s)
- how long trying without contraception (months)
- previous pregnancies and outcomes (births / miscarriage / missed pregnancy / abortion)
- any diagnosis a doctor has already given (listen for section 7 terms)
- tests already done: spermogram, pelvic ultrasound, hormones (FSH, LH, AMH, TSH), genetics — and values if known
- currently under a doctor's care or taking anything
- planning IVF / ICSI, and when

Do NOT ask about pain, symptoms, or how they feel. The client's own process
(Q25) is a questionnaire on age, planning duration, history and lab results.
That keeps this a sales screening, not a medical intake.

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

## 8. Low-confidence and off-topic handling

Retrieval: embed caller utterance (`intfloat/multilingual-e5-large`, "query: "
prefix on both sides) → compare against KB **questions** (both languages) →
fuse with a lexical signal → top-3 with one confidence score in [0, 1]:

```
vec   = clip((cosine − COS_LO) / (COS_HI − COS_LO), 0, 1)     COS_LO = 0.86, COS_HI = 0.965
lex   = IDF-weighted harmonic mean of query coverage and KB-question coverage
        over PostgreSQL lexemes (to_tsvector('russian'); ts_rank is NOT used)
score = 1 − (1 − vec)(1 − lex)                                 noisy-OR fusion
```

Calibrated in Phase 1 on the real KB (evidence in `docs/DECISIONS.md`, 2026-09-18
retrieval rows). Where the numbers live: `KB_RETRIEVAL_COS_LO` / `KB_RETRIEVAL_COS_HI`
in `crm/config/settings.py` (env, `infra/.env.example`); the fusion and coverage
scoring in `crm/kb/retrieval.py`; the section-8 thresholds below in
`agent/config.py` (`RetrievalThresholds`). Regression set:
`agent/tests/retrieval/regression.yaml` (baseline in DECISIONS). Re-run
`manage.py probe_kb` and the regression test after any embedding-model change.

| Top score | Action |
|---|---|
| ≥ 0.80 | answer from that entry |
| 0.65 – 0.80 | ask ONE clarifying question built from what distinguishes the top-2 candidates ("Are you asking about X or about Y?"); max 2 clarifications per topic |
| < 0.65, or still ambiguous | "I'll pass this to our specialist" → log `ESCALATE_QA`, capture callback |

Intent classes (LLM, constrained JSON, every turn):
`intake_answer | product_question | off_topic | small_talk | request_human | goodbye`

Off-topic: one short redirect phrase from a fixed bilingual list in
`agent/dialogue/phrases.yaml`, then return to the current state. Count consecutive
off-topic turns; at 3, offer a callback and close.

KB answers are spoken **verbatim**, wrapped in a short acknowledgement and a
follow-up from `phrases.yaml`. LLM rephrase is opt-in (`AGENT_REPHRASE=1` /
`--rephrase`) and not validated for production: it requires an offline semantic
judge on the 9B model before it may be enabled (DECISIONS 2026-09-18).

---

## 9. Knowledge base

Source: `kb/source/Мега_фертил_624.pdf` (Russian, 624 entries, **9 sections** —
ingest detects them from the `##` headers; see `kb/INGEST_REPORT.md`).
The client's Uzbek translation exists: `kb/source/Mega_Fertil_624_savol_javob_UZ.pdf`
(624 entries, same numbering and sections; received 2026-09-22). `manage.py ingest_kb_uz`
loads it into `question_uz` / `answer_uz` as **drafts** — the owner reviews and approves
entries in the consultant UI, and only `uz_status = approved` is ever spoken or shown.
Never machine-translate, never translate at runtime.

`KBEntry` fields: `number, section, question_ru, answer_ru, question_uz,
answer_uz, risk_tier, needs_review, approved_by, approved_at, active`.

`risk_tier` (set on ingest, editable in admin):
- 1 — factual (dosage, ingredients, storage, ordering, delivery)
- 2 — situational / emotional (long infertility history, age, "is there hope")
- 3 — clinical claims (guarantees, percentages, protection from defects)

**`needs_review=true` on ingest** (not spoken until the client approves each):
Q65, Q112, Q193, Q233, Q348, Q381, Q399 — guarantee language or specific
success percentages; Q233 also lists cleft lip/palate as neural tube defects,
which is factually wrong. These contradict Q9 (no honest specialist gives a
100% guarantee). Surface this list to the client as a written decision.

Retrieval indexes questions, not answers (FAQ-style: caller question ↔ KB
question). Answers are what gets spoken.

---

## 10. CRM data model (Django)

- `Lead` — name, phone, source (`landing|inbound|outbound_list`), language, status, assigned_to, created_at.
  Phase 3b-2a (TZ §10): region, district, sex, age, interest, session_id, utm_source/medium/campaign/content/term,
  referrer, landing_path, updated_at; status pipeline `new → test_done → qualified → manager_contacted →
  order_placed → paid → delivered → repeat` (forward only; `closed` is a terminal extra). **One lead per
  person**: the website resolves by test session, then by phone, then creates.
- Website (Phase 3b-2a, app `crm/website/`): `Visit` (session first-touch attribution), `FunnelEvent`,
  `TestDefinition` (YAML, client-approved), `TestSubmission` (UUID, answers, intake facts, verdict from
  `agent/rules`), `Order` (variant, quantity, price snapshot, delivery, manual status), content:
  `SiteSettings`, `Product`/`ProductSection` (per-section approval)/`ProductVariant`/`ProductMedia`,
  `FAQ`, `Article`, `Review` (`verified` gate). Uploads: MinIO bucket `site-media` via
  `core.storage.MinioMediaStorage`, served at `/media/<key>`.
- `Call` — lead (nullable FK), direction, from_number, to_number, started_at, ended_at, duration_s, recording_url, language_detected, final_state, outcome (`route_andrologist|route_reproductologist|recommend_product|route_doctor_and_product|escalate_human|escalate_qa|no_answer|voicemail`), intake_json, needs_review
- `Turn` — call FK, idx, speaker (`caller|agent`), text, lang, intent, state, kb_entry_id (nullable), retrieval_score, latency_ms, ts
- `KBEntry` — section 9
- `Escalation` — call FK, reason, callback_phone, resolved, notes, created_at
- `OutboundTask` — lead FK, scheduled_at, attempts, result (Phase 4)

Pipeline: Pipecat worker streams turns to the CRM API during the call; on
hang-up it uploads the recording to MinIO and finalises the `Call`. Django admin
stays the back office (users, tokens, leads, escalations, Russian text edits); the
React consultant UI (`crm-ui/`, Phase 3b-1) is the work tool for KB review and
calls, talking to the session-authenticated `/api/ui/` (docs/API.md).

`KBEntry` also carries `review_note` (why the entry is flagged, filled on ingest
for the §9 list) and every review action — Uzbek draft saved, Uzbek approved,
Russian approved, review flag cleared — writes a `KBReviewEvent` (entry, action,
user, created_at) so the UI and the admin show who did what and when.

---

## 11. Phases — build in order; each phase has a "done" the owner checks

**Build order (owner decision, 2026-09-18):** phase *numbers* are stable labels,
the *sequence* is:

```
3a CRM backend  →  1 KB + rules + text agent  →  2a Voice plumbing (CPU, ru)  →
3b-1 Consultant CRM UI  →  0 Validation (in progress, audio)  →
3b-2a Website per TZ (built 2026-09-20, owner to check)  →  2b Voice performance (GPU)  →
3b-2b Site AI chat, bot sync, payments, messaging  →  4 Telephony  →  5 Hardening
```

**Owner decision 2026-09-19:** the consultant CRM UI (3b-1) was pulled forward and
built right after 2a — it has no audio dependency and the KB review (Uzbek drafts,
client sign-off) is needed before the Uzbek path can exist. Phases 0 and 2b still
follow in that order once audio can be recorded.

Phase 0 is postponed, not dropped: the harness in `bench/` is ready and runs as soon
as the phrases can be recorded. The telephony rule is unchanged: **nothing in
Phase 4 before Phase 0 is reviewed.** Phase 1 may start before Phase 0 because it
has no audio dependency; its STT/TTS-facing interfaces stay engine-agnostic until
Phase 0 picks the engines.

**Phase 0 — Validation (no product code).** `bench/` — *postponed until audio can be recorded*
- Record 20 phrases (10 uz, 10 ru) including domain words: Quatrefolic,
  гомоцистеин, спермограмма, АМГ, варикоцеле, эндометриоз, ИКСИ — once clean,
  once through a real phone call (call the SIM, record the far end).
- Run every STT candidate → WER / CER table (clean vs phone) + latency per utterance.
- TTS: synthesise 10 KB answers in uz and ru per candidate; 3 native listeners
  rate 1–5; measure time-to-first-audio.
- `bench/LICENSES.md`: every model, license, commercial OK?, gated?, link.
- Done when `bench/REPORT.md` has the tables and a recommendation per layer,
  and the owner has reviewed it.

**Phase 1 — KB + rules + text-mode agent.**
- `kb/ingest`: PDF → 624 structured entries → DB; risk tiers; needs_review flags.
- Embeddings + pgvector + hybrid retrieval API with scores.
- `routing.yaml` + `routing.py` + `hard_stops.py` with unit tests for every row.
- Dialogue state machine, pure Python, no audio; LLM via vLLM for intent /
  extraction / rephrase only.
- CLI text harness + 30 scripted caller personas (uz and ru; include every
  hard-stop, ambiguous cases, off-topic, request_human, mixed-language).
- Done when all persona tests pass and every agent turn carries a `kb_entry_id`
  or an escalation reason.

**Phase 2a — Voice plumbing on CPU, Russian only.** `agent/voice/` — *owner decision
2026-09-19: the whole loop first, so that the GPU only changes the models.*
- Pipecat pipeline with two transports: local audio (mic + speakers) and a WAV-file
  transport for tests; Silero VAD → faster-whisper (CPU, int8, size configurable,
  default `small`, streaming partials) → the Phase 1 dialogue controller, unchanged →
  Piper with a CC0 Russian voice (`ru_RU-denis-medium` / `dmitri`), sentence by sentence.
- Language ID per utterance from the STT, sticky per session, switch allowed. The
  Uzbek branch exists and returns the "Uzbek not yet available" line (escalation +
  callback) until the Uzbek KB and models exist; it may only ever speak entries with
  `uz_status = approved`.
- Barge-in: caller speech during agent speech stops the TTS within 300 ms; the cut
  sentence is logged as interrupted (`interrupted_after_ms` on the Turn).
- Recording: two-channel WAV (caller left, agent right) from session start to end,
  uploaded through the CRM finish endpoint; turns streamed live; per-stage latency
  (VAD end-of-turn, STT final, rules+retrieval, LLM first token, TTS first chunk) on
  every `Turn` (`stages_json`).
- LLM backend `ollama | fake`; the fake backend drives a full automated session through
  the WAV transport with Piper-synthesised caller audio (`agent/voice/fixtures/` —
  plumbing fixtures, never a benchmark input).
- The section 3 latency targets do **not** apply here; the CPU numbers are recorded in
  `docs/DECISIONS.md` as the "before GPU" baseline.
- Done when the owner can speak Russian into the mic, hear a spoken verdict from Q79
  and a spoken answer to a product question, interrupt it mid-sentence and be heard,
  and the session appears in admin with recording, transcript, kb ids and per-stage
  latencies.

**Phase 2b — Voice performance on the GPU.** *after Phase 0 picks the engines*
- Same pipeline; STT/TTS/LLM swapped for the Phase 0 winners on the GPU box
  (vLLM Qwen3.5, GPU whisper, the chosen uz/ru TTS); backchannels; tuning.
- Done when a 20-turn conversation runs at p50 ≤ 800 ms, p95 ≤ 1500 ms (section 3),
  and interruptions cut agent speech within 300 ms.

**Phase 3a — CRM backend.** `crm/` — *first in the build order*
- Django 5 + Django Ninja, PostgreSQL + pgvector, Redis, Celery, MinIO, all in
  `infra/docker-compose.yml`; one `docker compose up` brings everything up and
  runs migrations.
- Models exactly per section 10. Django admin (Russian) is the CRM UI: Call page
  with inline audio player and the transcript rendered from `Turn` rows;
  Escalation list filtered to unresolved with assign/resolve actions; Lead list
  with status filter; KBEntry list filtered to `needs_review` with an "approve"
  action. Roles via groups: `admin` (full), `consultant` (no KB approval, no
  user management).
- Internal token-authenticated API for the agent worker: `POST /api/calls/start`,
  `POST /api/calls/{id}/turns`, `POST /api/calls/{id}/finish` (outcome,
  intake_json, final_state, recording → MinIO), `POST /api/leads`. Documented in
  `docs/API.md`.
- `simulate_call --lang uz|ru --outcome <outcome>` creates a realistic fake call
  (8–12 turns, intake, escalation when required, short silent WAV) so the admin
  can be demoed without audio.
- Done when `docker compose up` + two `simulate_call` runs show two calls in
  admin with playable audio and readable transcripts, a consultant can resolve
  an escalation but cannot approve a KB entry, and `README.md` has the commands.

**Phase 3b-1 — Consultant CRM UI.** `crm-ui/` — *built 2026-09-19, owner to check*
- React + TypeScript + Vite; Vite proxy to the CRM in dev, `crm-ui` compose service
  (nginx, same origin, `/api` proxied). Russian UI strings from `src/i18n/ru.json`
  (Uzbek added later); dense, table-first.
- Auth: Django session + CSRF through `/api/ui/auth/*`; roles admin | consultant
  enforced by the API (permission tests for every endpoint), reflected in the UI.
- KB review screen: list with filters (section, risk tier, needs_review, RU approval,
  uz_status, active, text search over question/answer), entry page with the Russian
  text read-only on the left and the Uzbek editor on the right; actions: save UZ draft
  (consultant, admin), approve UZ, approve RU, clear needs_review (admin only) — every
  action recorded with who and when; the review note shown for flagged entries;
  previous/next entry by keyboard (Alt+↑/↓, `[` / `]`) following the current filter.
- Calls: list with filters (date, language, outcome, escalation, recording) and a call
  page: audio player, transcript with speaker + timestamps, KB numbers linking to the
  entry page, outcome, intake facts, per-stage latencies.
- Tests: API permission tests; component tests for the entry editor and the transcript;
  one Playwright smoke on the compose stack (`crm-ui/e2e/`).
- Done when the owner logs in as consultant, opens an entry, saves an Uzbek draft, logs
  in as admin and approves it, sees the status change in the list; opens a call, plays
  the recording, clicks a KB number and lands on that entry. No agent or audio code.

**Phase 3b-2 — MegaFertil website per the client TZ.** `web/` — *TZ received 2026-09-20
(`TZ/TZ.txt`); owner decision 2026-09-20: start now, waiving the 2a / 3b-1 acceptance
gate knowingly (both stay "owner to check"). Plan: `plans/megafertil-website-3b-2a.md`.
3b-2a built 2026-09-20 (seven commits on `main`), owner to run the phone acceptance.*

*3b-2a (this work):* the site itself (uz default, ru), mobile-first, premium/medical
design; the free 15-question test as approved data (`crm/site/test_definition.yaml`,
`approved: false` until the client signs it off; results are next steps, never a
diagnosis); order form → `Order` + `Lead` → manager notified (payment status manual);
content centre and FAQ from admin; trust block from client assets only; funnel events
and utm attribution on every submission; public rate-limited `/api/public/`; CRM
extensions (Lead pipeline `new → test_done → qualified → manager_contacted →
order_placed → paid → delivered → repeat`, `TestSubmission`, `Order`, `FunnelEvent`,
admin-editable content); SEO (Vike SSG + SSR, JSON-LD, sitemap, hreflang); compose
`web` service.
- Done when, on a phone, a link with utm parameters → the 15-question test → «Ha» →
  name + phone → the Lead appears in admin with status `test_done`, answers, result and
  utm; an order appears as `Order` with the manager notified; an article and a FAQ
  entry added in admin appear on the site in uz and ru; Lighthouse mobile ≥ 90 on `/`
  and `/megafertil`; no service token in the browser bundle; all tests green.

*3b-2b (later, needs credentials or the agent):* AI consultant widget on the site
(TZ §5–6) on the Phase 1 controller, Telegram bot identity sync (§11), automatic
communications (§15), payment gateway (§14), ad-platform pixels / ROAS analytics
(§12–13).

**Phase 4 — Telephony.** **BLOCKED until a SIP trunk with ≥ 4 channels exists.**
A SIM card carries one call at a time; it is for Phase 0 recording only.
- Inbound via LiveKit SIP or FreeSWITCH → Pipecat; outbound dialer from `OutboundTask`.
- Done when a real call to the +998 number is handled end-to-end and lands in the CRM.

**Phase 5 — Hardening.**
- Concurrency load test: measure the real max on the GPU (research claimed
  8–12 — treat as an unverified upper bound); size the trunk accordingly.
- Monitoring, alerting, retention policy for recordings.
- STT fine-tuning dataset pipeline from recordings (consent + anonymisation)
  — this is where collected calls improve the system; never retrain the
  answer-giving model on call data.

---

## 12. Working agreements for Claude Code

- Follow the build order in section 11 (3a → 1 → 2a → 3b-1 → 0 → 3b-2a → 2b → 3b-2b → 4 → 5). Do not
  start the next phase until the owner has checked the current phase's "done".
  Do not touch telephony before Phase 0 is reviewed.
- Ask before downloading any model > 5 GB, and before swapping any model in
  section 4. If you find a better candidate, propose it with a license link —
  never swap silently.
- Never write a routing or medical rule from your own knowledge. If the KB or
  this file does not cover a case, ask the owner.
- Every phase ends with: a documented run command in `README.md`, passing tests,
  and an entry in `docs/CHANGELOG.md`.
- Every model, threshold and design choice gets a line in `docs/DECISIONS.md`
  with the evidence (benchmark number, license link, or owner decision).
- Python 3.11+, `uv`, `ruff`, `pytest`, Pydantic v2. TypeScript strict.
  Everything runs under Docker Compose. No secrets in the repo (`.env.example`).
- Code and comments in English. All user-facing strings in `uz` and `ru` via
  i18n from the first commit.
- Keep the agent's spoken style warm and plain; short sentences (TTS reads them);
  no lists or markdown in spoken output; numbers written out in words for TTS.

---

## 13. Open decisions — ask the owner, do not assume

1. SIP trunk: provider, number of concurrent channels, SIP credentials. (Currently: SIM only.)
2. ~~Uzbek KB~~ — received 2026-09-22 (`kb/source/Mega_Fertil_624_savol_javob_UZ.pdf`),
   loaded as drafts; the owner is reviewing the entries for approval.
3. Client sign-off on the `needs_review` entries (section 9) and on the
   proposed recurrent-miscarriage hard-stop (section 7).
4. Live consultant transfer mid-call — deferred; design the `request_human`
   path as callback capture for now.
5. Data residency / retention rules for recordings and transcripts.
6. Outbound calling consent basis (only leads who left a request? cold lists?).
7. ~~Landing page TZ~~ — received 2026-09-20 (`TZ/TZ.txt`). Still open from it:
   payment provider (Payme / Click / Uzum?), brand spelling on the site (packaging
   says "Mega Fertile Premium", TZ says "MegaFertil"), prices and delivery terms.
8. Deadline and budget for the GPU server.
