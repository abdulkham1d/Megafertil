# API

The CRM serves exactly two things besides the Django admin (`/admin/`): the public website
API below (`/api/public/`, no credentials) and uploaded media (`/media/<key>`). The agent
worker API (`/api/calls`, `/api/kb`, `/api/leads`, service tokens) and the CRM UI API
(`/api/ui/`) were removed on 2026-10-15 together with the voice agent and the React UI;
their last description is in git at the tag `before-website-only`.

Conventions: phones are digits with an optional leading `+` (Uzbek: `+998` and nine digits);
errors are `{"detail": "..."}` with `404`, `409`, `422`, `429`.

---

# Public website API (`/api/public`)

Unauthenticated endpoints behind the website (`web/`). The website container proxies
**only** this prefix (and `/media/`) to the CRM; nothing else of the CRM is reachable from
the public origin. Every write is rate-limited per client address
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
still exists. The verdict is computed by `agent/rules` (the routing table, CLAUDE.md section 7)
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
