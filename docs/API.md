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
  "stages": {"rules_retrieval_ms": 55, "llm_first_token_ms": 900, "tts_first_chunk_ms": 180},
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
| `stages` | optional per-stage latencies (ms) from the voice pipeline (Phase 2a). Keys: caller turns `vad_end_ms`, `stt_final_ms`; agent turns `rules_retrieval_ms`, `llm_first_token_ms`, `tts_first_chunk_ms`, and `interrupted_after_ms` when the caller barged in. Unknown keys or negative values → `422`. Re-posting the same `idx` replaces them (the voice pipeline re-posts an agent turn when it is interrupted). |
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

### GET /leads/call-language?phone= — `200`

```json
{"language": "ru", "source": "lead", "lead_id": 16}
```

The language the agent uses for a call with this number, asked once before its first word
(owner decision 2026-10-04). The newest lead with the number gives its `language` (the
site language the person used when leaving it); an unknown or unreadable number gets
`{"language": "uz", "source": "default", "lead_id": null}` (`AGENT_DEFAULT_LANGUAGE`).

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

`include_review: true` (optional, default false) also ranks `needs_review` entries. It is a
diagnostic for the retrieval regression set only: the agent never sends it, and the
dialogue controller refuses to speak an unapproved hit regardless.

Response: a list of hits, best first:

```json
[{"entry_id": 511, "number": 511, "lang": "ru", "question": "На сколько дней хватает одной упаковки (180 капсул)?",
  "answer": "Один комплект из 180 капсул ...", "section": "Приём, дозировки, безопасность и совместимость",
  "risk_tier": 1, "needs_review": false, "active": true, "score": 0.94, "vec_score": 0.9, "fts_score": 0.4,
  "cosine": 0.955}]
```

`cosine` is the raw embedding cosine (null when the entry was not a vector candidate);
`vec_score` is that cosine scaled by `KB_RETRIEVAL_COS_LO` / `COS_HI` (CLAUDE.md §8).

`answer` is the answer in the requested language (empty when that language has no
text yet). Entries awaiting client approval never appear here, so a question whose only
match is unapproved escalates (rule 7).

### GET /kb/entries/{number} — `200` / `404`

One entry by its KB number (the agent uses it for verdict lines and the Q9 close).
Includes `uz_status` (`missing` | `draft` | `approved`): the Uzbek path may only speak
an entry whose Uzbek text is approved (Phase 2a); search in `lang: "uz"` and the
`status` counts already apply that filter.

### GET /kb/status — `200`

`{"entries": 624, "speakable": 617, "languages": {"ru": 617, "uz": 0}}` — the agent refuses
to start a session in a language with no speakable entries.

---

# CRM UI API (`/api/ui`, Phase 3b-1)

Used by the React consultant UI in `crm-ui/`. Same Django process, separate Ninja
instance at `/api/ui/`, **Django session** authentication instead of the service
token: the browser logs in once, the session cookie is the credential, and every
unsafe request (`POST`/`PUT`) carries the CSRF token from the `csrftoken` cookie in
the `X-CSRFToken` header. The UI must be served from the same origin as the API
(the Vite dev proxy and the `crm-ui` nginx container both do that).

Roles are the Django groups of Phase 3a: `admin` (superusers count as admin) and
`consultant`. A logged-in user without a role gets `403` everywhere. Status codes:
`401` no session, `403` no role / missing permission / CSRF failure, `404`, `409`
(action not applicable), `422` (validation).

Interactive docs at `/api/ui/docs` when `DJANGO_DEBUG=1`.

## Auth

| Endpoint | Auth | Notes |
|---|---|---|
| `GET /auth/me` | none | `{"authenticated": false}` or `{"authenticated": true, "username", "role", "permissions"}`; always sets the `csrftoken` cookie — call it first |
| `POST /auth/login` `{"username","password"}` | CSRF | `200` = the `me` payload; `401` bad credentials or inactive user; `403` no CRM role. Django rotates the CSRF token on login: read the cookie again afterwards |
| `POST /auth/logout` | session | `204` |

`permissions` flags (UI hints; every endpoint re-checks the Django permission):

| Flag | Django permission | admin | consultant |
|---|---|---|---|
| `kb_view` | `kb.view_kbentry` | ✓ | ✓ |
| `kb_draft_uz` | `kb.draft_uz_kbentry` | ✓ | ✓ |
| `kb_approve_uz` | `kb.approve_uz_kbentry` | ✓ | – |
| `kb_approve` | `kb.approve_kbentry` | ✓ | – |
| `calls_view` | `calls.view_call` | ✓ | ✓ |

## Knowledge base review

All require `kb.view_kbentry`; the actions require the permission named.

### GET /kb/meta

`{"sections": [{"name", "count"}, …] (PDF order), "counts": {"total", "needs_review",
"approved", "uz_draft", "uz_approved"}, "risk_tiers": [1, 2, 3], "uz_status":
["missing", "draft", "approved"]}`.

### GET /kb/entries — filtered list, ordered by number

Query parameters, all optional: `section` (exact), `risk_tier` (1–3), `needs_review`
(`true`/`false`), `approved` (`true`/`false`, i.e. `approved_at` set), `uz_status`
(`missing`|`draft`|`approved`), `active`, `q` (case-insensitive substring of the four
texts; `Q511` / `511` selects by number), `page` (≥ 1), `page_size` (1–200, default 50).

```json
{"items": [{"number": 511, "section": "…", "question_ru": "…", "risk_tier": 1,
            "needs_review": false, "approved": false, "uz_status": "missing", "active": true}],
 "total": 624, "page": 1, "page_size": 50}
```

### GET /kb/entries/numbers

The same filters, returns the matching numbers in order (`[3, 9, 40, …]`). The entry
page uses it for previous/next so navigation follows the reviewer's filter.

### GET /kb/entries/{number}

```json
{"id": 12, "number": 65, "section": "…", "question_ru": "…", "answer_ru": "…",
 "question_uz": "", "answer_uz": "", "risk_tier": 3, "needs_review": true,
 "review_note": "Формулировка-гарантия. …", "approved": false, "approved_by": null,
 "approved_at": null, "active": true, "uz_status": "missing", "uz_approved_by": null,
 "uz_approved_at": null,
 "events": [{"action": "save_uz_draft", "user": "consultant", "at": "2026-09-19T06:16:42+05:00"}],
 "can": {"draft_uz": true, "approve_uz": false, "approve": false, "clear_needs_review": false}}
```

`events` is the audit trail, newest first (`save_uz_draft` | `approve_uz` | `approve_ru`
| `clear_needs_review`); the Django admin actions write the same rows. `can` reflects
the current user's permissions only — the buttons still depend on the entry's state.

### PUT /kb/entries/{number}/uz — `kb.draft_uz_kbentry`

`{"question_uz": "…", "answer_uz": "…"}` (each ≤ 5000 chars, both required, trimmed).
Sets `uz_status = draft` (or `missing` when both are empty) and **voids a previous
Uzbek approval** (`uz_approved_by/at` cleared) — an edited text is a new draft.
Returns the entry.

### POST /kb/entries/{number}/approve-uz — `kb.approve_uz_kbentry`

Marks the Uzbek text approved (`uz_status = approved`, `uz_approved_by/at`). `409`
when the entry has no Uzbek question **and** answer. Only approved texts are spoken,
searched or counted on the Uzbek path (Phase 2a).

### POST /kb/entries/{number}/approve — `kb.approve_kbentry`

Client sign-off on the Russian text: sets `approved_by/at` and clears `needs_review`.
Works on any entry (the list filter `approved` tracks sign-off progress over the 624).

### POST /kb/entries/{number}/clear-review — `kb.approve_kbentry`

Clears `needs_review` **without** recording a sign-off (`approved_by` stays empty);
the `review_note` is kept for the record. `409` when the entry is not flagged.

## Calls

Require `calls.view_call`.

### GET /calls — newest first

Filters: `date_from`, `date_to` (ISO dates, inclusive, Asia/Tashkent), `lang`
(`uz`|`ru`), `outcome` (section 10 values), `has_escalation`, `has_recording`,
`needs_review` (`true`/`false`), `q` (phone or lead name substring), `page`, `page_size`.

```json
{"items": [{"id": 9, "started_at": "…", "ended_at": "…", "direction": "inbound",
            "from_number": "+998…", "to_number": "+998…", "caller_number": "+998…",
            "language_detected": "ru", "outcome": "recommend_product", "final_state": "CLOSE",
            "duration_s": 195, "has_recording": true, "has_escalation": false,
            "open_escalations": 0, "needs_review": false, "turns_count": 21, "lead_name": null}],
 "total": 9, "page": 1, "page_size": 50}
```

### GET /calls/{id}

The list item plus `intake_json` (object), `lead` (`{id, name, phone}` or null),
`escalations` (`id, reason, callback_phone, notes, resolved, resolved_at, assigned_to,
created_at`) and `turns`, ordered by `idx`:

```json
{"idx": 14, "ts": "…", "offset_s": 132, "speaker": "agent", "text": "…", "lang": "ru",
 "intent": "", "state": "RULES", "kb_entry_id": 79, "kb_number": 79,
 "retrieval_score": 1.0, "latency_ms": 5688,
 "stages": {"rules_retrieval_ms": 62, "llm_first_token_ms": 1265, "tts_first_chunk_ms": 137,
            "interrupted_after_ms": 2741}}
```

`offset_s` is seconds since `started_at`; `kb_number` is what the UI shows and links
(`/kb/{number}`); `stages` is empty for text sessions and simulated calls.

### GET /calls/{id}/recording

Streams the recording (`audio/wav`, HTTP ranges, `Cache-Control: private, no-store`)
behind the session — the `<audio>` element points straight at it. `404` when the call
has no recording or the object is missing from storage. Recordings never get a public
or pre-signed URL (rule 12).

## Leads (read-only, Phase 3b-2a)

`leads.view_lead` (admin and consultant). Writes stay in the admin for now.

### GET /leads — newest first

Query: `phone` (any spelling, normalised to `+998…`), `status` (pipeline value),
`source` (`landing|inbound|outbound_list`), `q` (name contains), `page`, `page_size`.
Returns the standard page of `{id, name, phone, source, language, status, region,
interest, utm_source, utm_medium, utm_campaign, landing_path, created_at, updated_at}`.

### GET /leads/{id}

The list item plus `district, sex, age, referrer, utm_content, utm_term`,
`submissions` (the lead's free-test submissions: `id, lang, started_at, finished_at,
verdict, result_key, kb_numbers, wants_contact, answers, facts, lifestyle`) and
`orders` (`public_id, sku, quantity, amount, currency, status, delivery_method, region,
created_at`). `404` for an unknown id. The website smoke (`web/e2e/smoke.spec.ts`)
checks the acceptance chain through this endpoint.

---

# Public website API (`/api/public`, Phase 3b-2a)

Unauthenticated endpoints behind the website (`web/`). The website container proxies
**only** this prefix (and `/media/`) to the CRM; the token API and the UI API are not
reachable from the public origin. Every write is rate-limited per client address
(`PUBLIC_RATE_WRITE` per 10 minutes for forms, `PUBLIC_RATE_AUTOSAVE` for answers and
events; `429` with `Retry-After`), the client address is taken `PUBLIC_TRUSTED_PROXIES`
hops from the right of `X-Forwarded-For`, and forms carry a honeypot field `website`
that must stay empty (a filled one returns the normal response and stores nothing).
No third-party service is involved (CLAUDE.md rule 12). Phones must be Uzbek
(`+998` + nine digits; nine bare digits get the prefix).

Every write accepts the attribution block captured by the site on the first page view:

```json
{"session_id": "8+ chars", "utm_source": "", "utm_medium": "", "utm_campaign": "",
 "utm_content": "", "utm_term": "", "referrer": "", "landing_path": ""}
```

The first request for a `session_id` creates a `Visit` with those values; later requests
never overwrite them (first touch). Leads created from the site copy them.

## Content (read-only, `lang=uz|ru`, default uz)

| Endpoint | Returns |
|---|---|
| `GET /content/settings` | `brand_name, phone, telegram, delivery_text, order_note, currency` |
| `GET /content/product` | `name`, approved `sections[{key,text}]` (TZ §7 items 1–6), approved + active `blocks[{kind,slug,title,text,source_kb}]` (product story: mechanism / component / comparison / audience / course / safety, text verbatim from the KB entries in `source_kb`), active `variants[{id,sku,title,capsules,price,old_price}]`, published `media[{kind,url,title}]` |
| `GET /content/faq` | entries published in that language |
| `GET /content/reviews` | **verified** reviews only |
| `GET /content/articles?category=&page=&page_size=` | published in that language; `{items,total,page,page_size}` |
| `GET /content/articles/{slug}` | `body_html, author, meta_description` + summary; `404` unless published in that language |

## The free test

The definition is a `TestDefinition` row the client approves in admin. The site serves
the newest **approved** row, so a new draft (`manage.py load_test_definition`) never
replaces the approved test; `WEBSITE_TEST_PREVIEW=1` serves the newest row of any state
(the dev stack sets it for the owner's acceptance). With no approved row and no preview
`available` is `false` and the site shows the callback form. A session keeps the
definition it started on (`definition_checksum`) for autosave and finish while that row
still exists. The verdict is computed by `agent/rules` — the voice agent's routing table —
from the intake facts the answers map to; lifestyle answers are stored, never scored.

**Branching (`show_if`, definition v2).** Each question carries `show_if`, a list of
`{question, in[]}`: the question is asked only when every condition holds, and a
condition holds when the earlier question it names is itself asked and was answered with
one of the option keys in `in`. An empty list means always asked. The server is the
authority: answers to questions that are hidden at finish (the visitor went back and
changed an earlier answer) are accepted by autosave and stored, but never reach the
intake facts. Definition v2 ships every `show_if` empty, so it asks and scores exactly
what v1 does; the audience table the client signs is `docs/TEST_BRANCHING_TABLE.md`.

**Audience wording (`text_by_planning`).** Each question also carries `text_by_planning`,
a map from a `planning` option key to the question text worded for that audience, in the
requested language; a key that is absent means `text`. The keys must be options of the
earlier `planning` question and every variant needs uz and ru text. Wording never changes
what is asked or scored. Definition v2 ships every map empty: the client has not approved
any audience wording yet (rule 11).

| Endpoint | Notes |
|---|---|
| `GET /test/definition?lang=` | `{available, draft, name, version, questions[{key,text,help,options[{key,label}],show_if[{question,in[]}],text_by_planning{planning_key: text}}]}` |
| `POST /test/sessions` `{lang, …attribution}` | `201 {id (UUID), finished, answered[], result_key}`; `409` when not available |
| `PUT /test/sessions/{id}/answers` `{answers: {key: option}}` | autosave, merges; validated against the session's definition; answers to hidden questions are accepted; `422` unknown question/option; `409` after finish |
| `POST /test/sessions/{id}/finish` `{lang}` | `{result_key, cta (product|specialist|consult), title, paragraphs[], no_guarantee, kb[]}` — idempotent; only answers to visible questions are scored; `paragraphs` are the KB entries the rules name (verbatim), `no_guarantee` is Q9 for product results |
| `POST /test/sessions/{id}/contact` `{wants_contact, name, phone, website}` | `Ha` → one Lead per person (session, then phone, then new) with status `test_done`, manager notified; `Yo'q` → recorded; `409` before finish |

Stored answers are never returned by any endpoint.

## Orders, events, callbacks

| Endpoint | Notes |
|---|---|
| `POST /orders` `{variant_id, quantity 1–20, name, phone, region (code), district, address, delivery_method courier|pickup|post, comment, lang, …attribution, website}` | `201 {id (UUID), amount, currency}`; price snapshotted from the variant; Lead → `order_placed` (or `repeat` when the phone ordered before); manager notified; `404` inactive variant, `422` validation |
| `POST /events` `{…attribution, events[≤20]{event, path, lang, ts}}` | `204`; `event` ∈ `page_view, viewed_product, test_started, test_abandoned, test_finished, checkout_started, checkout_abandoned, order_placed, callback_requested`; the lead is derived server-side from the session; 500 events per visit |
| `POST /leads` `{name, phone, lang, …attribution, website}` | `201 {ok}`; callback request → Lead (one per person) + `callback_requested` event + notification |

## Media

`GET /media/<key>` streams uploaded files (product photos, certificates, article covers)
from the `site-media` bucket with a day of caching; the website proxies `/media/*`.
