# Blueprint — MegaFertil website, Phase 3b-2a

Objective: build the public MegaFertil website per `TZ/TZ.txt` (client brief, Russian)
**without** the AI / marketing-automation features, plus the CRM extensions it needs.
Owner decision 2026-09-20 (`docs/DECISIONS.md`): Phase 3b-2 starts now; 2a and 3b-1 stay
"owner to check". Everything here is Phase **3b-2a**; the excluded features are **3b-2b**.

Mode: **direct** — the repository has no git remote, so there are no PRs. Each step ends
with one commit on `main` (the owner may push and open PRs later). Every step is
self-contained: a fresh session reads *Context brief* and can execute it cold.

Invariants checked after every step (`/verify`):
- `uv run pytest` green, coverage ≥ 80 % (pyproject floor), `uv run ruff check .` and
  `ruff format --check .` clean
- `cd web && npm run typecheck && npm test && npm run build` green
- no service token, secret or `.env` value in `web/` source or build output
- no medical rule, question, result text, review, certificate or statistic invented by
  the developer: all such content is data marked `approved: false` / `verified=False`
  until the client approves it in admin
- `docs/API.md`, `docs/DECISIONS.md`, `docs/CHANGELOG.md`, `README.md` updated in the
  same step that changes behaviour

## Scope split (from the TZ)

| TZ § | In 3b-2a (this plan) | 3b-2b (later, needs credentials / the agent) |
|---|---|---|
| 3 home | yes | — |
| 4 free test (15 questions) | yes, data-driven, results = next steps | — |
| 5–6 AI consultant, personalisation | — | site chat widget on the Phase 1 controller |
| 7 product page | yes (video/certificates/reviews render only from client assets) | — |
| 8 trust block | yes, admin-fed | — |
| 9 funnel events | raw `FunnelEvent` log | dashboards, retargeting |
| 10 CRM fields + status pipeline | yes | — |
| 11 Telegram ↔ site identity | — | bot |
| 12 attribution | utm/ref captured per session, stored on every submission | ad-platform pixels, ROAS |
| 13 analytics | counts page in admin | full analytics |
| 14 shop | order form → Order + Lead → manager notified; **payment status manual** | payment gateway |
| 15 automatic communications | — | messaging |
| 16 content centre | yes, admin articles (empty state until the client writes) | — |
| 17 SEO | yes (Vike SSG + SSR, JSON-LD, sitemap, hreflang) | — |
| 18 mobile-first | yes | — |
| 19 design | yes (taste-skill + brand indigo from the packaging) | — |
| 20 admin panel | Django admin extended | React admin |
| 21 security | public API rate-limited, honeypot, Turnstile hook, PII in CRM only | — |

## Architecture decisions (recorded in DECISIONS)

- **Frontend**: `web/` = React 19 + TypeScript + Vite 7 + **Vike** (`vike`, `vike-react`,
  `@vikejs/hono`): marketing pages pre-rendered at build (`prerender: true`), article
  pages SSR at request time (`prerender: false`), one Node (Hono) server in the `web`
  container that also proxies `/api/*` to the CRM. Rationale: TZ §17 (crawlable HTML,
  OG previews for Telegram/Instagram links) is impossible with a client-only SPA; Vike
  stays inside the fixed "React + TS + Vite" stack (no Next.js).
- **Styling**: Tailwind v4 via `@tailwindcss/vite`, tokens as CSS variables; `motion`
  for the few animations; `@phosphor-icons/react`; self-hosted **Manrope** (Cyrillic +
  Latin, OFL) via `@fontsource-variable/manrope`. Design read (taste-skill §0):
  *trust-first premium consumer, medical, mobile-first; dials VARIANCE 5 / MOTION 3 /
  DENSITY 4; single accent = the packaging indigo; no AI-purple gradients, no beige+brass.*
- **Languages**: uz default at `/…`, Russian at `/ru/…`; every string from
  `web/src/i18n/{uz,ru}.json`; `hreflang` pairs on every page.
- **Backend**: new Django app `crm/site/` (models, admin, public API, test definition
  loader); third Ninja instance `/api/public/` with no auth, per-IP rate limiting on
  the Django cache (Redis in compose, locmem in tests), honeypot field, optional
  Cloudflare Turnstile verification (`TURNSTILE_SECRET` env, off when empty). The
  service-token API and the session UI API are untouched.
- **Test content**: `crm/site/test_definition.yaml` (uz + ru), `approved: false`,
  questions limited to CLAUDE.md §6.1 intake facts + TZ §6 lifestyle; scoring maps to
  three *next-step* results (consultation / specialist / product may fit); the server
  computes the result; admin shows "DRAFT — client to approve".
- **Orders without payments**: `Order.status` new → confirmed → paid → delivered → cancelled,
  changed by the manager in admin; `paid_at` / `delivered_at` manual. Notification =
  Celery task `site.tasks.notify_manager` (email when `MANAGER_EMAIL` + `EMAIL_*` set,
  otherwise a log line) — channel swap is one function.
- **Assets**: the client's three product photos are real (`web/public/img/product/`).
  Higgsfield may generate decorative visuals only; each goes to
  `web/public/img/placeholders/` and is listed in `web/ASSETS.md` with its prompt.

## Steps

| # | Step | Depends on | Parallel with | Model |
|---|---|---|---|---|
| 1 | Contract, scaffold, design system, compose `web` | — | — | strongest (design read) |
| 2 | CRM app `website`: models, migrations, admin, media, notifications | — | 1 | default |
| 3 | Public API `/api/public/` + test definition (rules reuse) + rate limiting | 2 | — | default |
| 4 | Test wizard page | 1, 3 | — | default |
| 5 | Home, product, trust, FAQ, consultation, order pages | 1, 3, 4 | — | strongest (design) |
| 6 | Content centre (SSR articles) + SEO | 4, 5 | — | default |
| 7 | Compose stack, Playwright smoke, docs, owner acceptance | 6 | — | default |

Sequential on one checkout (direct mode): 4 and 5 share `src/i18n`, the layout and the
API client, so they are not run in parallel.

Rollback for any step: `git revert <step commit>`; migrations in step 2 are additive
(new tables + nullable/defaulted columns) so a revert of code alone is safe.

---

### Step 1 — Contract, scaffold, design system, compose `web`

**Context brief.** Repo: Django CRM in `crm/` (Ninja APIs at `/api` token, `/api/ui`
session), React consultant UI in `crm-ui/` (the conventions to copy: `src/i18n/*.json`,
`src/api/client.ts`, Vitest setup in `src/test/`, Playwright `e2e/`, nginx compose
service). CLAUDE.md §4 fixes React + TypeScript + Vite. The taste skill is installed at
`.agents/skills/design-taste-frontend/SKILL.md` (read §0–§4, §6, §9). Client photos are
already in `web/public/img/product/` (180-capsule front, 180 lifestyle, 45 lifestyle).

**Tasks**
1. Docs: DECISIONS rows (owner decision + gate waiver, taste skill installed and
   reviewed, Vike SSR, direct git mode, assets policy); CLAUDE.md §5 (`/web` line),
   §11 (3b-2a / 3b-2b text), §12 order; README status row.
2. `web/` scaffold: `package.json` (vike, vike-react, @vikejs/hono, hono, react 19,
   tailwindcss + @tailwindcss/vite, motion, @phosphor-icons/react,
   @fontsource-variable/manrope, i18next + react-i18next, vitest + testing-library,
   @playwright/test, typescript strict), `vite.config.ts`, `tsconfig`, `pages/+config.ts`
   (vike-react, `prerender: true`, `ssr: true`), `+Layout.tsx` (header, language
   switch, footer), `+Head.tsx`, `server/index.ts` (Hono: vike + `/api/*` proxy to
   `CRM_INTERNAL_URL`), `src/i18n/{uz,ru}.json`, `src/styles.css` (tokens), `src/lib/`
   (locale from URL, api client with session id + utm), page stubs for `/`, `/megafertil`,
   `/test`, `/order`, `/articles`, `/faq`, `/ru/*` mirrors, 404.
3. Design tokens from the packaging: indigo accent, cool neutrals, radius scale, type
   scale (Manrope); button/input primitives with WCAG AA contrast; reduced-motion
   support; light theme locked (medical, no dark mode in 3b-2a — documented).
4. `infra/web.Dockerfile` (node:22-alpine, `npm ci`, `npm run build`, `node dist/server`)
   and compose service `web` on `WEB_PORT` (8081) with `CRM_INTERNAL_URL=http://crm:8000`;
   `.env.example`.
5. `web/ASSETS.md` (client photos listed as real; placeholder policy).

**Verification**: `npm run typecheck`, `npm test` (a smoke test that the layout renders
both languages), `npm run build` produces `dist/client/index.html` and `dist/client/ru/index.html`;
`docker compose build web` succeeds; `curl localhost:8081/` returns HTML with `lang="uz"`.

**Exit**: commit `feat(web): Phase 3b-2a scaffold — Vike, design system, compose web`.

---

### Step 2 — CRM app `site`: models, migrations, admin, notifications

**Context brief.** `crm/leads/models.py` has `Lead(name, phone, source, language,
status, assigned_to, created_at)`; roles in `crm/core/roles.py` (`CONSULTANT_PERMISSIONS`
whitelist); admin is Russian (`crm/locale/ru/LC_MESSAGES/django.po`, test
`core/tests/test_mo.py::test_every_msgid_in_code_is_translated` enforces translations);
Celery app in `crm/config/celery.py`; migrations must not be reformatted by ruff
(excluded). TZ §10 lists the CRM fields, §14 the order fields, §20 admin needs.

**Tasks**
1. `Lead` additions (nullable/defaulted): `region`, `district`, `sex`, `age`,
   `utm_source/medium/campaign/content/term`, `referrer`, `landing_path`, `interest`,
   `session_id` (indexed). Status choices → the TZ pipeline
   `new, test_done, qualified, manager_contacted, order_placed, paid, delivered, repeat`
   with a data migration mapping the Phase 3a values.
2. New app `crm/site/`: `Product` + `ProductVariant` (sku 180 / 45, capsules, price,
   old_price, active), `SiteSettings` (singleton: brand name uz/ru, phone, Telegram,
   delivery text uz/ru, order note), `FAQ` (question/answer uz+ru, order, published),
   `Article` (slug, title/lead/body uz+ru, cover, category, published_at, author name),
   `Review` (name, city, text uz+ru, rating, `verified` default False, source note),
   `ProductMedia` (image/video url, kind, order), `TestSubmission` (session_id, lead
   nullable, lang, answers JSON, score, result_key, started_at, finished_at,
   wants_contact, utm…), `Order` (lead, variant, quantity, amount, currency, region,
   district, address, delivery_method, comment, status, paid_at, delivered_at,
   session_id, utm…), `FunnelEvent` (session_id, lead nullable, event, path, lang,
   utm…, ts).
3. Admin: every model registered in Russian; `Review` list filtered to unverified with
   a "verify" action (admin only); Order list with status filter and the manager
   actions; TestSubmission read-only with a rendered answers table; a simple
   "Воронка" admin view with counts per event and per lead status (TZ §13 minimum).
4. Roles: consultant gets view/change on Order and Lead, view on TestSubmission and
   FunnelEvent, view on content; admin everything (content editing + verify).
5. `site/tasks.py::notify_manager(kind, pk)` Celery task (email if configured, else log),
   called on Lead-with-contact and Order creation.
6. Tests: models (status mapping migration, Review never listed unless verified),
   admin permissions (consultant cannot verify a review or edit price), notify task.

**Verification**: `uv run pytest crm`, ruff, `manage.py makemigrations --check`.

**Exit**: commit `feat(crm): site app — products, content, test submissions, orders, funnel events`.

---

### Step 3 — Public API `/api/public/` + test definition + rate limiting

**Context brief.** Ninja instances live in `crm/config/api.py` (`/api`, token) and
`crm/config/ui_api.py` (`/api/ui`, session) — see `core/ui_auth.py` for the auth class
pattern and `core/pagination.py`. Public traffic must never carry the service token
(docs/API.md). Cache: `settings.CACHES` (add Redis in compose via `REDIS_URL`, locmem
default).

**Tasks**
1. `crm/config/public_api.py`: `NinjaAPI(auth=None, urls_namespace="public")` at
   `/api/public/`; `site/public_api.py` routers.
2. `site/security.py`: `rate_limit(key, limit, window)` on the Django cache (429 with
   `Retry-After`), honeypot check (`website` field must be empty → 202 and drop),
   Turnstile verify (`TURNSTILE_SECRET`; skipped when empty), client IP from
   `X-Forwarded-For` only behind the compose proxy (`PUBLIC_TRUST_PROXY=1`).
3. Endpoints (all JSON, `lang` uz|ru):
   `GET /content/settings`, `GET /content/product`, `GET /content/faq`,
   `GET /content/reviews` (verified only), `GET /content/articles` (published, paged),
   `GET /content/articles/{slug}`; `GET /test/definition`;
   `POST /test/sessions` → id; `PUT /test/sessions/{id}/answers` (autosave, idempotent);
   `POST /test/sessions/{id}/finish` → result computed server-side;
   `POST /test/sessions/{id}/contact` (name, phone, wants_contact) → Lead
   (status `test_done`), notify; `POST /orders` → Order + Lead (`order_placed`), notify;
   `POST /events` (FunnelEvent, batched, 20 per request max); `POST /leads`
   (callback request from the site).
   Every write accepts the attribution block (`session_id`, `utm_*`, `referrer`,
   `landing_path`) and validates phones with `core.schemas.clean_phone`.
4. `crm/site/test_definition.yaml` (DRAFT, `approved: false`) + loader + scorer; when
   `approved` is false the definition endpoint still serves it but flags `draft: true`
   and the wizard shows a discreet "test under review" note.
5. Tests: each endpoint happy path + validation + 429 + honeypot + Turnstile mocked;
   scorer on the fixture; no token required; the token API and UI API still 401/403 as
   before.
6. `docs/API.md` section "Public API".

**Verification**: `uv run pytest crm`, ruff.

**Exit**: commit `feat(crm): public API for the website — content, test, orders, events`.

---

### Step 4 — Test wizard page

**Context brief.** `/test` (uz) and `/ru/test`. Definition from
`GET /api/public/test/definition?lang=`; sessions from step 3. TZ §4: 15 questions,
one per screen, result, "Siz bilan mutaxassis bog'lanishini xohlaysizmi? Ha / Yo'q",
contact form on Ha; must be perfect on a phone. FunnelEvent names: `test_started`,
`test_abandoned` (on unload with an unfinished session, via `navigator.sendBeacon`),
`test_finished_no_phone`, `result_no_order`.

**Tasks**
1. Wizard: progress bar, one question per screen, big tap targets, back/next, autosave
   after each answer, resume from `localStorage` session id, keyboard support.
2. Result screen from the server's `result_key`: next-step text, CTA per result, the
   Ha/Yo'q prompt; contact form (name, phone with +998 mask, consent line) → Lead;
   thank-you state with the manager-callback promise.
3. `prerender: false`? No — the shell is static; data loads client-side; `ssr: true`
   with an SSR-safe skeleton.
4. Vitest: reducer/navigation logic, validation, resume; Playwright (dev server):
   complete the 15 questions with a mocked API.

**Exit**: commit `feat(web): free fertility test wizard`.

---

### Step 5 — Home, product, trust, FAQ, order pages

**Context brief.** TZ §3 (first screen: name, product photo, positioning, key benefit,
three CTAs — the taste skill allows 1 primary + 1 secondary in the hero, so "Order" and
"Free test" are the hero CTAs and "Consultation" sits in the sticky mobile bar and the
next section), §7 (product page structure 1–15), §8 (trust), §14 (order form). Content
comes from the public API (settings, product/variants/prices, media, FAQ, verified
reviews). The KB's spoken-style answers (`kb/entries.json`) are the only approved
source for product facts; copy on the site must not add claims (rule 7/8).

**Tasks**
1. Home: split hero (photo right on desktop, first on mobile), "for whom" (three
   scenarios: men / women / couples — TZ §2), how it works (test → result → consultant
   → order), trust strip (admin-fed: certificates only when uploaded), FAQ teaser,
   sticky bottom CTA bar on mobile.
2. Product page `/megafertil`: sections 1–15 of TZ §7 in that order; composition and
   dosage text from the KB entries the client approved (Q511/Q512/Q515 — flag the
   Q515 vs Q511 dosage contradiction from `kb/INGEST_REPORT.md` as "client to
   resolve", show the pack text only); certificates/video/reviews sections render only
   when content exists (no placeholder testimonials).
3. Order page: variant picker (180 / 45), quantity, name, phone, region/district
   (select lists for Uzbekistan's regions), address, delivery method, comment; total;
   submit → thank-you with the manager step; `checkout_abandoned` event.
4. FAQ page from admin FAQ; trust section component reused on home/product.
5. Vitest: order form validation + total; Playwright on dev server with mocked API.
6. Pre-flight per taste skill §9 (eyebrows ≤ 1 per 3 sections, no duplicate CTA
   intent, button contrast, hero fits the viewport at 390×844).

**Exit**: commit `feat(web): home, product, trust, FAQ and order pages`.

---

### Step 6 — Content centre (SSR) + SEO

**Tasks**
1. `/articles` list (categories from TZ §16 as filters, empty state) and
   `/articles/@slug` with `prerender: false` and `+data.ts` fetching server-side from
   `CRM_INTERNAL_URL`; `+Head` per page: title/description per language, canonical,
   `hreflang` uz/ru/x-default, Open Graph + Twitter with the product photo, JSON-LD
   (`Organization`, `Product` with offers from variants, `FAQPage`, `Article`,
   `BreadcrumbList`).
2. `sitemap.xml` and `robots.txt` served by the Hono server (articles pulled from the
   API), `web/public/` favicons/manifest.
3. Images: pre-generated responsive sizes of the client photos (`Pillow` script in
   `web/scripts/`), `<img>` with width/height/`loading=lazy`, `<picture>` for the hero.
4. Performance: Lighthouse mobile ≥ 90 on `/` and `/megafertil` (`npx lighthouse`, not a
   dependency); results noted in DECISIONS.

**Exit**: commit `feat(web): content centre and SEO`.

---

### Step 7 — Compose stack, Playwright smoke, docs, acceptance

**Tasks**
1. `web` service wired (Hono server, `/api` proxy, `CRM_INTERNAL_URL`); `crm` gets
   `CACHES` on Redis and `PUBLIC_TRUST_PROXY=1`; `DJANGO_ALLOWED_HOSTS`/CSRF notes.
2. Playwright smoke `web/e2e/smoke.spec.ts` against `WEB_PORT`: land with utm → test →
   Ha → contact → Lead in DB (checked through the UI API as admin) → order → Order in
   DB → article + FAQ created in admin appear on the site in uz and ru → no token in
   the bundle (`grep` the dist).
3. README "Phase 3b-2a" run steps; CHANGELOG entry; DECISIONS rows; `docs/API.md`
   final; CLAUDE.md §11 acceptance text.

**Exit**: commit `feat: Phase 3b-2a compose, smoke and docs`; owner runs the acceptance
on a phone.

---

## Open questions for the owner (answered = the plan's assumptions)

1. Brand spelling: the packaging says **MEGA FERTILE PREMIUM**, the TZ says
   *MegaFertil*. Assumed: site name "MegaFertil", product name "Mega Fertile Premium"
   in body text — confirm.
2. Prices for 180 and 45 capsules, delivery regions/costs, phone/Telegram of the
   managers — entered by the admin in `SiteSettings`/`ProductVariant`; the site shows
   "price on request" until set.
3. Payment provider (Payme / Click / Uzum?) — 3b-2b.
4. Test questions/results — draft shipped, client approves in admin.

---

## Review fixes (adversarial review, 2026-09-20) — adopted before execution

Critical
- **C1** App name: `site` is Python's stdlib module → the app is `crm/website/`
  (label `website`), added to ruff `known-first-party`.
- **C2** The test does not get its own scorer. Answers map to `IntakeFacts`
  (`agent/intake/schema.py`); the verdict comes from `agent/rules` (`hard_stops.triggered`
  then `routing.route` with `questions_asked=15, nothing_left_to_ask=True`) — CLAUDE.md
  rule 1, one routing engine. Result copy = the KB entries the rules name (Q77/Q78/Q79/
  Q82/Q106/Q43) verbatim in Russian plus the Q9 no-guarantee line where a product is
  mentioned; Uzbek uses the approved `answer_uz` when it exists, otherwise the draft uz
  result lines of the definition. The definition is a `TestDefinition` row (YAML text,
  `approved`, `approved_by/at`, checksum) with an admin approve action; while unapproved
  the public `/test` shows only the callback form unless `WEBSITE_TEST_PREVIEW=1`
  (owner acceptance on the dev stack). Lifestyle questions (TZ §6) are stored, never
  scored. The CRM image ships `agent/rules`, `agent/intake/schema.py`, `agent/config.py`
  with `PYTHONPATH=/app`.
- **C3** No build-time pre-rendering of admin-fed pages: every content page is SSR at
  request time (`prerender: false` globally; the Hono server keeps a 30 s in-memory
  cache per content endpoint); only the 404 shell is pre-rendered. A price change in
  admin must show on `/megafertil` within 60 s without a rebuild.
- **C4** The Hono server proxies only `/api/public/*`, strips `Cookie` and
  `Authorization` before forwarding, answers 404 for every other `/api/*`; the smoke
  asserts `/api/ui/auth/me` and `/api/calls` are 404 on the public origin.

High
- **H5** Rate limiting: Hono appends `X-Forwarded-For`; the CRM takes the address
  `PUBLIC_TRUSTED_PROXIES` hops from the right (1 in compose); write endpoints only,
  content GETs are not limited; IPv6 keyed by /64; fail-open with a log line when the
  cache is down; `CACHES` on Redis wired in step 3; tests with spoofed XFF.
- **H6** `TestSubmission.id` and `Order.public_id` are UUIDs; no endpoint returns
  stored answers; `finish` is idempotent; `PUT answers` after finish → 409; `contact`
  with an existing lead updates that lead, never a second one.
- **H7** One Lead per person: resolve by session (`TestSubmission.lead`), then by
  phone (latest Lead), else create; status moves only forward
  (`new < test_done < qualified < manager_contacted < order_placed < paid < delivered <
  repeat`; `closed` kept as a terminal extra); `repeat` when the phone already has an
  Order. CLAUDE.md §10 updated.
- **H8** No third-party host is contacted from the visitor's browser or the server
  (rule 12): no Turnstile (honeypot + rate limit + minimum time-to-submit instead;
  anything more is an owner decision), no picsum/Unsplash/simpleicons from the taste
  skill, no YouTube embeds (self-hosted MP4 or owner decision), CSP `default-src 'self'`.
- **H9** Product content (TZ §7 items 1–6) lives in `Product` per-language fields with
  a per-section `approved` flag, seeded as drafts that cite the source KB number; the
  public API returns approved sections only. Nothing about composition/dosage is
  hard-coded in the site.
- **H10** Media: `STORAGES["default"]` = a small MinIO-backed storage in `core/storage.py`
  (bucket `site-media`), `FileField`s on `ProductMedia`, `Article.cover`, served by the
  CRM view `/media/<key>` and proxied by Hono at `/media/*`; `pillow` added to the `crm`
  extra.
- **H11** `/consultation` page: callback form → `POST /api/public/leads` +
  `callback_requested` event. The TZ's "AI consultation" label waits for 3b-2b (owner to
  confirm the wording).

Medium / low (adopted)
- Status migration map: `new→new`, `in_progress→manager_contacted`, `callback→qualified`,
  `ordered→order_placed`, `closed→closed`; reversible `RunPython`; rollback = reverse
  migration then revert.
- `PUBLIC_SITE_URL`, `WEB_PORT`, `CRM_INTERNAL_URL` in `.env.example`; og:image is a
  1200×630 JPEG generated from the client photo.
- Funnel events: `page_view`, `test_started`, `test_abandoned` (`pagehide` +
  sendBeacon), `checkout_started`, `checkout_abandoned`, `order_placed`,
  `callback_requested`; absences (`test_finished_no_phone`, `result_no_order`) are
  derived in the admin funnel view; the lead is derived server-side from the session;
  events validated against an enum, 20 per request, 500 per session.
- Notifications: per-phone limit (one per ten minutes), body = admin link + id, email
  only when `EMAIL_*` + `MANAGER_EMAIL` are set.
- Result screen: no order CTA on hard-stop / doctor-only verdicts; sticky bar hidden on
  `/test`; never a percentage; the test's name is the client's to confirm.
- `TestSubmission.definition_checksum`; per-language `published` on Article/FAQ;
  `Order.unit_price` snapshot; one regions list shared by API validation and the form;
  `updated_at` everywhere; `Visit` row (session first-touch attribution) referenced by
  submissions, orders and events, utm copied onto the Lead for admin filters.
- Smoke uses `manage.py seed_website_demo` and a read-only `GET /api/ui/leads` instead
  of driving the Django admin UI.
- Taste-skill waivers: image-generation-first (§4.8) and external stock sources (§9.E)
  do not apply; the em-dash ban (§9.G) does not apply to Russian/Uzbek copy or verbatim
  KB text; dark mode (§6.C) waived. Precedence: CLAUDE.md > plan > skill.
- SSR robustness: `AbortSignal.timeout(3000)` + one retry on server fetches, degraded
  render with `Cache-Control: no-store`; compose healthcheck on `crm`
  (`/api/public/content/settings`), `web` waits for it; Hono sets `X-Frame-Options`,
  `Referrer-Policy`, CSP.
- Honeypot returns the same 201 shape as a real submission (nothing stored).
- Uzbek apostrophe standardised on U+02BB (ʻ) in i18n JSON.
- Acceptance is LAN/dev-stack only: HTTPS, backups and a production app server are
  Phase 5 (TZ §21 remaining items).
- `TestSubmission` rows without a lead: retention is open decision 5; noted, not solved.

## Execution log (2026-09-20)

| Step | Commit | Notes |
|---|---|---|
| 1 | `6bfabbd` | Vike scaffold, design system, compose `web` |
| 2 | `1d54683` | CRM app `website` (renamed from `site`, review C1) |
| 3 | `e486bcc` | `/api/public`, test on `agent/rules`, rate limiting |
| 4 | `19ab09d` | test wizard + consultation; code-review fixes (radiogroup, idempotent next, focus, aria) |
| 5 | `fdb3582` | home, product, FAQ, order; `seed_website_demo`; Reveal without Motion |
| 6 | `e4b415b` | content centre, JSON-LD, og image, responsive photos, nh3; Lighthouse 92 / 94 |
| 7 | — | leads UI API, acceptance smoke 4/4, README / CHANGELOG / DECISIONS / API docs |

Owner acceptance on a phone is still to be run (CLAUDE.md §11). Open items are listed in
`README.md` "Phase 3b-2a" and CLAUDE.md §13.7.
