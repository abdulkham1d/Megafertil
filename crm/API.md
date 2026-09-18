# CRM internal API

Base URL: `http://<crm-host>:8000/api`. Interactive docs at `/api/docs` when
`DJANGO_DEBUG=1`. Consumers: the agent worker (Phase 2+) and the landing backend
(Phase 3b). Not a public API: every request carries a service token.

## Authentication

```
Authorization: Bearer <token>
```

Issue a token once per service; the secret is printed once and never stored:

```bash
docker compose -f infra/docker-compose.yml exec crm python manage.py create_service_token --name agent-worker
```

Deactivate or rename tokens in admin → *Сервисные токены*. `401` on a missing,
unknown or inactive token.

## Conventions

- Phones: digits with an optional leading `+`, 9–15 digits. Spaces, dashes and
  parentheses are stripped (`+998 90 123-45-67` → `+998901234567`).
- Timestamps: ISO 8601; naive values are rejected by the server's `USE_TZ` handling —
  send an offset (`2026-09-18T10:15:00+05:00`).
- Enumerations are exactly the CLAUDE.md values (section 6, 8, 10). Unknown values → `422`.
- Errors: `{"detail": "..."}` with `401`, `404`, `409`, `413`, `422`.

## Call lifecycle

```
answered ──► POST /calls/start ──► POST /calls/{id}/turns (one per turn, streamed)
                                          │
hang-up  ──► POST /calls/{id}/finish (outcome, intake, recording) ◄──┘
```

### POST /calls/start — `201`

Register the call the moment it is answered (rule 9: recording starts at answer).

```json
{
  "direction": "inbound",
  "from_number": "+998901234567",
  "to_number": "+998712000000",
  "started_at": "2026-09-18T10:15:00+05:00",
  "lead_id": null,
  "language_detected": null
}
```

`started_at` defaults to now. `lead_id` (optional) must exist (`404` otherwise);
without it the CRM links the most recent `Lead` whose phone equals the caller's number.

Response (`CallOut`, also returned by `finish`):

```json
{"id": 17, "lead_id": 3, "direction": "inbound", "from_number": "+998901234567",
 "to_number": "+998712000000", "started_at": "...", "ended_at": null, "duration_s": null,
 "outcome": "", "final_state": "", "language_detected": "", "recording_url": "",
 "needs_review": false}
```

### POST /calls/{id}/turns — `201` created / `200` updated

One turn per request, sent as soon as the turn is final. Idempotent on `(call, idx)`:
re-sending an index overwrites that row (safe retries).

```json
{
  "idx": 4,
  "speaker": "agent",
  "text": "Bir yuz sakson kapsuladan iborat bitta quti o'ttiz kunga mo'ljallangan.",
  "lang": "uz",
  "state": "QA",
  "intent": null,
  "kb_entry_id": 511,
  "retrieval_score": 0.91,
  "latency_ms": 640,
  "ts": "2026-09-18T10:16:12+05:00"
}
```

| Field | Notes |
|---|---|
| `speaker` | `caller` \| `agent` |
| `state` | `GREETING` \| `LISTEN` \| `INTAKE` \| `RULES` \| `QA` \| `CLOSE` |
| `intent` | caller turns: `intake_answer` \| `product_question` \| `off_topic` \| `small_talk` \| `request_human` \| `goodbye`; agent turns: omit |
| `kb_entry_id` | primary key of the `KBEntry` the agent's answer is grounded on (rule 2). `422` if it does not exist. Omit for greetings/intake questions. |
| `retrieval_score` | 0.0–1.0 top cosine/hybrid score behind the answer |
| `latency_ms` | end of caller speech → first agent audio |
| `ts` | defaults to server time |

Response: `{"id": 88, "call_id": 17, "idx": 4, "speaker": "agent", "kb_entry_id": 511}`.

### POST /calls/{id}/finish — `200` (multipart/form-data)

Finalises the call and stores the recording in MinIO. One call per call: `409` if
already finished.

| Form field | Required | Notes |
|---|---|---|
| `outcome` | yes | `route_andrologist` \| `route_reproductologist` \| `recommend_product` \| `route_doctor_and_product` \| `escalate_human` \| `escalate_qa` \| `no_answer` \| `voicemail` |
| `final_state` | yes | state at hang-up |
| `intake_json` | no | JSON **object** string (the intake schema from CLAUDE.md 6.1); default `{}` |
| `ended_at` | no | defaults to now; `duration_s` is computed from `started_at` |
| `language_detected` | no | `uz` \| `ru` |
| `needs_review` | no | `true` to flag the call for a human look |
| `escalation_reason` | when outcome is `escalate_*` | `hard_stop` \| `request_human` \| `low_confidence` \| `off_topic_limit` \| `intake_incomplete` \| `other` — creates the `Escalation` row (rule 3) |
| `escalation_callback_phone` | no | defaults to the caller's number |
| `escalation_notes` | no | free text for the consultant |
| `recording` | no | file part, WAV preferred; max 200 MB (`413`) |

```bash
curl -X POST http://localhost:8000/api/calls/17/finish \
  -H "Authorization: Bearer $TOKEN" \
  -F outcome=escalate_human -F final_state=CLOSE \
  -F 'intake_json={"hard_stop": "tubal_blockage"}' \
  -F escalation_reason=hard_stop -F escalation_notes="tubal blockage stated by caller" \
  -F recording=@call-17.wav
```

An `escalate_*` outcome without `escalation_reason` is rejected with `422` and nothing
is persisted (the CRM will not accept a hand-over without a captured callback).

## Leads

### POST /leads — `201`

```json
{"name": "Dilnoza", "phone": "+998901234567", "source": "landing", "language": "uz"}
```

`source` ∈ `landing` (default) \| `inbound` \| `outbound_list`. Always creates a new
row with `status = new`; duplicates by phone are merged by hand in admin. The public
landing form must not hold a service token in the browser: Phase 3b puts a small
backend (rate limit + anti-bot) in front of this endpoint.

## Recordings

`recording_url` in responses is an internal locator (`s3://recordings/calls/2026/09/18/17.wav`).
It is not a link. Humans listen through admin → Звонки → the call page, which streams
the object behind the admin login with HTTP range support.

## Knowledge base (Phase 1)

### POST /kb/search — `200`

Hybrid retrieval over **speakable** KB questions (active, not `needs_review`): pgvector
cosine on `multilingual-e5-large` embeddings + PostgreSQL full-text search, fused into one
score in `[0, 1]`. The agent applies CLAUDE.md section 8 to `score` (≥ 0.80 answer,
0.65–0.80 clarify, else escalate).

```json
{"query": "Сколько капсул в упаковке?", "lang": "ru", "top_k": 3}
```

Response: a list of hits, best first:

```json
[{"entry_id": 511, "number": 511, "lang": "ru", "question": "На сколько дней хватает одной упаковки (180 капсул)?",
  "answer": "Один комплект из 180 капсул ...", "section": "Приём, дозировки, безопасность и совместимость",
  "risk_tier": 1, "needs_review": false, "active": true, "score": 0.94, "vec_score": 0.9, "fts_score": 0.4}]
```

`answer` is the answer in the requested language (empty when that language has no
text yet). Entries awaiting client approval never appear here, so a question whose only
match is unapproved escalates (rule 7).

### GET /kb/entries/{number} — `200` / `404`

One entry by its KB number (the agent uses it for verdict lines and the Q9 close).

### GET /kb/status — `200`

`{"entries": 624, "speakable": 617, "languages": {"ru": 617, "uz": 0}}` — the agent refuses
to start a session in a language with no speakable entries.
