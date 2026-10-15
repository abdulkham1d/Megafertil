# Changelog

All notable changes to this project. Format: one section per phase milestone,
newest first.

## The project is the website and its Django admin (2026-10-15)

- Owner decision: only the public website and its Django admin remain. Removed: the voice
  agent (`agent/` dialogue, LLM backends, voice pipeline, text chat; the Uzbek/Russian two-agent
  design and the call-language lookup of 2026-10-04 with it), the Phase 0 speech benchmark
  (`bench/`), the React consultant UI (`crm-ui/`), the agent worker API and the CRM UI API, the
  KB retrieval and embedding code, the service tokens, the call recording storage, and the
  Django apps `calls` and `escalations`; compose lost `crm-ui`, `ollama` and `bench`. The Docker
  volumes and images of Ollama and the embedding cache were deleted. The scratch folder of the
  abandoned Uzbek voice downloads, `D:\megafertil-navoiy` (17 GB, outside the repo), could not be
  removed by the tooling (protected path): the owner deletes it by hand.
- Kept: `web/`; `crm/` apps `core`, `leads`, `kb` (models, admin approval actions, ingest) and
  `website`; `agent/rules`, `agent/intake/schema.py` and their 38 tests (the free test's
  verdict); db (pgvector image), redis, minio, crm, worker, web and the nightly backup.
- Data: nothing was deleted from the database except the credentials table of the removed
  service tokens (`core.0003_delete_servicetoken`). The tables `calls_*` and `escalations_*`
  (14 old test calls) stay as unused leftovers until the owner says to drop them.
- The CRM image no longer installs torch, sentence-transformers or any speech library (621 MB,
  down from a multi-GB image); `uv.lock` lost about 4,900 lines. The backup treats the
  `recordings` bucket as optional. Python tests: 344 passed. The state before all this is the
  git tag `before-website-only`.

## Call language from the CRM, Uzbek by default (2026-10-04)

- Owner decision: two language agents with one shared brain. Before its first word the voice
  agent asks the CRM (`GET /api/leads/call-language?phone=`): the caller's newest lead gives the
  language of the site they used; an unknown number gets Uzbek (`AGENT_DEFAULT_LANGUAGE`). The
  language is then fixed for the call (`LanguagePolicy(locked=True)`): what the STT detects is only
  logged. An Uzbek call greets in Uzbek and is recorded as Uzbek; until the Uzbek pack exists it
  says the fixed "not yet available" line and takes a callback. `python -m agent.voice` gained
  `--lang auto|uz|ru` and `--caller-number`; the Russian demos in the README use `--lang ru`.
  Tests: `crm/leads/tests/test_call_language.py`, `agent/tests/voice/test_call_language.py`;
  whole suite 695 passed.

## Uzbek pages without Russian text, no KB numbers on the site (2026-10-02)

- Follow-up after a full scan with every disclosure opened (2026-10-03): the Uzbek «components» section
  started each paragraph with a Russian ingredient name ("Коэнзим Q10:", "Цинк:"), because the seed
  used one label list for both languages. It now uses the Uzbek names the product blocks already show
  (`COMPONENT_LABELS_UZ`). Scan of 7 pages in uz and ru: no KB numbers; on uz pages the only Russian
  word left is «Русский», the language switch's own name.

- Owner request: the Uzbek pages showed Russian text (product blocks and sections whose Uzbek
  text is not approved yet fell back to Russian) and KB numbers ("Q72"). Now the public API serves
  each language's own text only: a block, section, settings text, pack or photo title without an
  approved Uzbek text is left out of the Uzbek page, never shown in Russian. The Q-number chips
  under the product blocks and "Q72" in the figure-strip note are gone; the KB sources stay in the
  admin. A scan of the live uz pages finds no Cyrillic line and no KB number ("koenzim Q10" is
  the ingredient). Until the owner approves the Uzbek text of the 41 source KB entries, the
  Uzbek product page shows no story blocks or sections; `seed_website_demo --approve` then fills
  them in Uzbek. Layout guard: 116 passed, 26 known fixmes (the four Q-number fixmes now pass).

## CRM UI proxy fix (2026-09-28)

- CRM UI: after the crm container was recreated (a restart with changed settings, or a rebuild), every
  `/api` call from the CRM UI failed with 502, so nobody could log in there, while the admin kept working.
  nginx had resolved `crm` once at start and kept the old address. `infra/crm-ui.nginx.conf` now asks
  Docker's DNS again every 10 s. Checked by recreating crm (its address moved from 172.18.0.3 to
  172.18.0.10): the CRM UI API kept answering without a crm-ui restart.

## Wave 1 of the finish plan (2026-09-26)

Steps from `plans/megafertil-finish.md` wave 1 (no owner input needed), one commit each.

Added
- Payments (plan D4-1): a payment provider interface in `crm/website/payments/` with the manual provider as the only implementation, selected by `PAYMENT_PROVIDER` (default `manual`; an unknown name is a configuration error). No gateway, no credentials, no network call; placing an order is unchanged (the order stays `new` until the manager confirms it). The real provider (Payme / Click / Uzum) waits for the owner's choice.
- B7-1: administrator action log (TZ §21). The admin now shows Django's LogEntry read-only to the admin role only. Every custom admin action (KB, escalations, reviews, product sections and blocks, the test definition, orders), every CRM UI KB review action and every login or logout (admin and CRM UI) writes a log row with the acting user. Phone numbers are masked; no password or IP is logged.
- Admin: the dashboard's Recent actions panel leaves out logins and logouts.
- Backups (plan B3-1): a `backup` compose service (pgvector pg16 image + `mc`). Once a night at `BACKUP_AT` (02:30 Tashkent) it writes a pg_dump -Fc checked with `pg_restore --list`, a manifest with the row counts of the key tables taken in the same snapshot, and an `mc mirror` (never --remove) of the recordings and site-media buckets to `BACKUP_DIR` (default `backups/`, gitignored, local disk only). Retention keeps the newest dump of each of the last 14 days plus each of the last 8 weeks. Run once by hand: `docker compose -f infra/docker-compose.yml run --rm backup once`. Any failure logs a FAILED line and exits non-zero.
- Quality guards (plan Q0): the Playwright `layout` project (`web/e2e/layout.spec.ts`, page matrix and probes in `web/e2e/helpers/site.ts`) checks every public page in uz and ru, light and dark, at 360 / 390 / 1280 / 1440 against the redesign rulebook: no sideways scroll, no clipped headings or buttons, a one-line desktop nav, both CTAs on the first phone screen, a short hero, no em / en dash outside verbatim text, no KB numbers, no number eyebrows, few micro-labels, and the frozen anchors. Known failures are `test.fixme` named with the step that fixes them (B1, R5, R6). `web/e2e/fixtures/frozen.json` and `web/src/lib/frozen.test.ts` freeze routes, nav, anchors, form fields, test ids, funnel events, wordmark and legal copy; `copy.test.ts` adds uz/ru key parity, no empty strings and U+02BB in Uzbek. Performance baseline for later steps in `web/e2e-shots/baseline.json` (Lighthouse `/` 90, `/megafertil` 91; critical JS 161 kB gz).
- Funnel report (plan B4-1, TZ §13): the admin funnel page (`/admin/website/funnelevent/`) now takes a date range (`?from=&to=`, whole Tashkent days) next to the period links; a date it cannot read falls back to the period and the page says so. It also shows conversion by step, average cheque, repeat purchases, top pages, landing-page effectiveness and exit pages, with «—» for a metric that has nothing to count yet. Every new table becomes one card per row on a phone (below 576px). FunnelEvent gets indexes on (visit, ts) and (event, ts) (website migration 0003).
- Public claims (plan PUBLIC-CLAIMS, rule 7): the public content API and the test result now withhold any row that names or quotes a KB entry flagged needs_review or inactive, or a risk tier 3 claim the client has not approved (Q9, the no-guarantee line, excepted). The gaps closed: FAQ entries were not checked against the KB at all; product blocks only by their own approval, sections only by their first source number; articles, reviews and the settings texts not at all; the test result showed tier 3 entries that routing points at (Q232, Q472 in the proposed recurrent-miscarriage hard stop) and, in Russian, a flagged Q9 as the no-guarantee line. A scan of the live public API found no such text shown today. Proved in uz and ru on the real KB by crm/website/tests/test_public_claims.py.
- Product blocks and sections (review of PUBLIC-CLAIMS): editing the text or the source KB numbers of an approved row voids its approval, so it leaves the site until someone approves the new text.
- Restore (plan B3-2): `restore` and `restore-check` in the backup image. `docker compose -f infra/docker-compose.yml run --rm backup restore-check` takes a fresh backup, restores it into the scratch database megafertil_restore_check, compares every manifest row count, restores one recording into a scratch bucket and compares its sha256 with the original, drops the scratch copies and prints RESTORE OK (`--self-test` proves that a wrong count fails). `restore <dump>` restores into the scratch database by default. The live database needs `--target megafertil --yes-i-know` with crm and worker stopped, and the previous database is kept as megafertil_pre_<stamp>. Media restores never overwrite or remove objects. The runbook is in README (Backups, Restore).
- Website (plan HERO-SSR): the hero lead, both calls to action and the product facts are in the server HTML at full opacity, so the first screen works with JavaScript off or still loading. The fade-in stagger now plays only when a visitor arrives from another page of the site. Checked with Vitest (server render, uz and ru) and with Playwright with JavaScript disabled (`web/e2e/order-flow.spec.ts`, "hero without JavaScript"). Lighthouse is unchanged: / 90, /megafertil 91.
- Free test branching (plan B2-1): questions can carry `show_if` conditions on earlier answers. The server decides which questions a visitor is asked, and answers to hidden questions are stored but never scored. The test definition moves to version 2 with every condition empty, so the test asks and scores exactly what version 1 does; the audience table for the client to sign is `docs/TEST_BRANCHING_TABLE.md`. `GET /api/public/test/definition` returns `show_if` and `text_by_planning` (per-audience wording, empty until the client approves one) per question.
- The public site now serves the newest approved test definition (and the newest of any state only with `WEBSITE_TEST_PREVIEW=1`), so a new draft can no longer replace the approved test. A test in progress finishes on the definition it started on. New command `manage.py load_test_definition` stores a changed definition file as a new unapproved draft.
- Test page: the question text, help line, option labels, result title, KB paragraphs and the no-guarantee line are marked `data-verbatim` (client-approved text, skipped by the own-copy guards); nothing visible changed.
- SEO (plan SEO-1): every page now has `og:locale:alternate` for the other language. The Organization JSON-LD logo (and the Article publisher logo) is a new square `/logo-512.png` of the brand mark instead of the lifestyle photo; og:image is unchanged. The site serves `/favicon.ico` (16/32/48 px) and `/apple-touch-icon.png` (180 px), rendered from `favicon.svg` by `node web/scripts/icons.mjs`. Each `sitemap.xml` URL now lists its uz/ru `xhtml:link` alternates plus x-default. Routes, titles, H1s, canonical and hreflang are unchanged; I checked this by diffing the rendered heads of production builds before and after.
- Performance guard (plan SEO-1, from the Q0 baseline): `node web/scripts/baseline.mjs` runs Lighthouse (or reads a run with `--run <label>`), measures critical JS the way Q0 did, and exits 1 when a score falls below `web/e2e-shots/baseline.json` or the gzip critical JS grows more than 5 %. On SEO-1: home 90/100/100/100, megafertil 91/100/100/100, critical JS +0.02 %.
- R1: type and palette specimens for the R2 decisions 9 and 10. `web/scripts/specimen.mjs` renders Piazzolla, Geologica and Wix Madefor Display with Onest, today's palette beside the proposal, at 390 and 1280, light and dark; the PNGs go to the gitignored `web/e2e-shots/redesign-proposal/`. The new `docs/DESIGN_AUDIT.md` 13.9 adds the glyph check (neither candidate has the Uzbek ʻ, U+02BB) and the proposed palette's contrast table. 13.1 and 13.2 now cite file:line and captures, and 13.5 lists the layout-guard fixmes.

## Fixes from the owner's phone check (2026-09-24)

The owner checked the site, the CRM UI and the admin on his phone and reported four
problems. The data behind point 2: the CRM log has no «Ha» request after either of his two
finished tests. The «Ha / Yo'q» card sat below the CTA row, so he opened «Batafsil» and later
sent the consultation form. That form created a `new` lead with no test and no utm, and the
utm link had been opened in a different browser session.

Fixed
- Website result screen: «Ha / Yo'q» comes straight after the result text, before the order and
  learn-more links. After «Ha» the contact form scrolls into view (no smooth scroll under
  reduced motion) and the name field gets focus.
- A callback or an order from a visit with a finished, unlinked test links that test to the lead
  and moves the lead forward to `test_done`. An existing lead with no utm at all takes the
  visit's utm (plus referrer and landing path when empty); nothing is overwritten.
- `order_placed` and `callback_requested` were stored twice (browser + server). Only the server
  records them now, with the lead. `/api/public/events` drops browser copies of these two
  events and of `test_started` / `test_finished`.
- Postgres ran out of connections ("too many clients already") and every request failed with a
  500. The cause: `CONN_MAX_AGE = 60` under `runserver`, which starts a thread per request, so
  every kept connection leaked. The setting is now `DJANGO_CONN_MAX_AGE`, default 0.
- `.webp` and `.avif` are registered with `mimetypes`: the slim image and Windows Python did not
  know them, so the local media fallback served photos as `application/octet-stream`.
- Rule 8 guard: in Uzbek, a product result showed the order button without the Q9 no-guarantee
  line, because Q9 is not approved in Uzbek yet. A product result whose Q9 line cannot be shown
  in the page's language now offers a consultation instead of an order.
- After «Yo'q» the confirmation gets focus and is announced, instead of focus jumping back to
  the result title.
- Site header on phones: the row was 39 px wider than a 360 px screen, and at 768-1023 px (tablets,
  phones in landscape) the desktop nav made it 174-256 px wider. Phones get one link to the other
  language; both codes and the desktop nav show from `lg`. The Uzbek hero word
  «rejalashtirayotganlar» was clipped; it carries a soft hyphen (plan step B6, for native review),
  and `copy.test.ts` guards long display words. Anchored sections clear the sticky header. The
  language and footer links, the CRM UI controls and the admin controls are 40 px tap targets on
  phones. CRM UI counts use Russian plural forms.
- Final phone QA round (2026-09-25/26): a hard-stop result (e.g. a caller under 18) no longer
  links to the product page (rule 3); the theme toggle and standalone text links are 40 px
  targets; the product gallery is even; split-section titles no longer overflow at 844 px; the
  Russian header fits at 1024-1056 px. Admin on phones: select2 boxes, inputs, icons, breadcrumbs
  and card links are 40 px, long filter values wrap, and the user page no longer shows a false
  «Please select an item in the list.» under the two-pane pickers. «9 минут назад» instead of
  «ago». CRM UI: the call's questionnaire shows Russian labels and values instead of schema keys,
  and the keyboard hint is hidden on phones.

Added
- Admin funnel page (`crm/website/analytics.py`): period links (today / 7 / 30 days / all,
  Tashkent days, default 30), counters for the period, «Последние прохождения теста» (contact
  state: lead link / отказался / телефон не оставлен / не завершён, utm) and «Последние
  визиты». The number of queries is fixed.
- Lead admin page: read-only tables of the lead's tests and orders. The name column reads «Имя».
- CRM UI on a phone: a two-row header, the calls and KB lists as cards below 640 px, the call
  page with a facts grid, a full-width player and transcript turn cards (stages folded), and the
  KB entry with Russian stacked over Uzbek. `crm-ui/e2e/mobile.spec.ts` runs at 390×844 in light
  and dark and checks the page against its own layout width.
- Admin on a phone (`core/static/core/admin.css`, which imports `admin-base.css` and
  `admin-cards.css`, plus `admin.js`; no template overrides): below 576 px change lists, tabular
  inlines and the funnel tables become one card per row with the column names as labels, so
  «Статус» and UTM show without swiping. From 576 to 991 px tables scroll inside their box. The
  date bar scrolls, filters sit in a two-column grid, the top-bar search boxes are hidden, the
  menu starts closed, forms stack, the two-pane picker stacks, transcript turns are cards, and
  print fits the paper width. The danger button passes contrast at every width, and the
  stacked-inline labels point at their own fields.
- Client documents in the trust block (admin data, not code): the sanitary-epidemiological
  conclusion № 504189 (valid until 27.04.2029) and the Ministry of Health permit № 001333 (2022,
  5 years) are product certificates on /megafertil#certificates, and the trust strip counts them.
  The efficacy and toxicology conclusions of 2022 came as cover pages only and are not
  published (rule 7).
- `manage.py seed_demo_content [--remove]`: one example labelled «Namuna» / «Пример» each for
  Article, Review (says it is a sample, not a customer), FAQ and product photo. It prints where
  each shows up and which KB entries to approve in Uzbek. It never invents prices, the phone or
  the Telegram handle.

## Redesign audit 3 and the finish-the-project plan (2026-09-22)

No production code changed.

Added
- `docs/DESIGN_AUDIT.md` section 13: tasteskill v2 section 11.B audit of the site after pass 3 and the
  themes (owner: "the website is ugly"). Fresh light/dark captures in `web/e2e-shots/redesign-before/`,
  three independent auditors plus an adversarial verifier: 99 findings confirmed (22 fail, 48 major,
  29 minor), 6 refuted. All of them with file:line in `docs/DESIGN_AUDIT_13_FINDINGS.md`. Two findings
  that are not visual come first: the hero lead and CTAs ship `opacity:0` in the server HTML, and the
  Uzbek product page shows Russian KB text.
- `plans/megafertil-finish.md`: 59 steps in waves with owner gates, drafted by two independent
  architects (backend, frontend/UX) and checked by a critic against every TZ section and CLAUDE.md
  rule. 53 binding review fixes and 31 owner decisions. Execution: `/multi-workflow`, one wave at a time.
- `infra/.env.example`: `TELEGRAM_BOT_TOKEN=` placeholder. The real token lives only in `infra/.env`.

## Light and dark (2026-09-22)

Owner asked for a light mode that can be switched on the website, in the admin and in the
consultant UI. All three follow the operating system until the visitor picks a theme.

Added
- Website: `src/lib/theme.ts` (cookie), `pages/+htmlAttributes.ts` (server-rendered
  `<html data-theme>`, no flash and no inline script — the CSP allows 'self' only),
  `ThemeToggle` in the header, dark values for every token in `src/styles.css`, and two
  new token pairs so a filled button and the inverted band do not invert with the page
  (`accent-solid` / `on-accent`, `band` / `on-band…`). `Vary: Cookie` on HTML responses.
- Consultant UI: dark tokens, a switch in the top bar, the choice in `localStorage`
  applied before the first paint from `index.html`.
- Admin: jazzmin's Light / Dark / Auto chooser enabled (navbar, palette icon), default
  "auto"; the bootswatch theme picker next to it hidden; the indigo lock has a dark pair.
- `scripts/shots.mjs <label> dark` captures every surface in the dark scheme.
- Tests: `src/lib/theme.test.tsx` (7), `ThemeButton.test.tsx`, and an e2e that switches
  the theme and reloads. web 61 unit, crm-ui 13, e2e 10/10, Lighthouse `/` 90,
  `/megafertil` 91, a11y 100.

Changed
- The admin funnel page shows the TZ §13 counters only; the raw event rows are gone from
  it and the model is off the sidebar (owner). Events are still recorded.

## Uzbek KB loaded (2026-09-22)

The client's Uzbek translation of the 624 Q&A (`kb/source/Mega_Fertil_624_savol_javob_UZ.pdf`)
arrived — CLAUDE.md §13.2 is closed.

Added
- `crm/kb/ingest/parse_uz.py`: parser for the translation's layout (TOC page, `N. question`
  + `— answer`, page footers), with the TOC counts as a cross-check.
- `manage.py ingest_kb_uz`: loads every entry as an Uzbek **draft** through
  `KBEntry.save_uz_draft` (a `KBReviewEvent` without a user marks the import), keeps
  approved text and existing drafts (`--replace-drafts` to overwrite), refuses to write on
  parse problems, writes `kb/INGEST_REPORT_UZ.md`, merges the drafts into `kb/entries.json`.
- The Russian `ingest_kb` no longer drops the Uzbek fields from `entries.json`.
- Consultant UI: review events without a user read "импорт перевода".
- Loaded on the dev stack: 624 drafts, 624 Uzbek question embeddings
  (`embed_kb --lang uz`), 0 approved — the owner is reviewing. Tests: 9 new in
  `crm/kb/tests/test_ingest_uz.py`; crm + agent 355 passed.

## Design pass 3 — motion design (2026-09-21)

Owner verdict after pass 2: still too still. `motion` (motion/react) adopted on the
owner's repeated request (DECISIONS), ui-ux-pro-max consulted for style and animation
rules, everything reduced-motion safe and server-visible.

Added
- `web/src/motion/`: provider (LazyMotion + `domAnimation` in a lazy chunk,
  `reducedMotion="user"`), tokens (one ease/duration/stagger vocabulary), `PageEnter`,
  `HeroPhoto` (settle + parallax), `Counter`, `CheckDraw`.
- Home: KB figure strip (`NumbersBand`, counts up on view), editorial running numbers on
  sections, hero copy stagger, staggered audience rows / process list with a drawn
  hairline / KB blocks, sticky bar that slides in after the hero, animated mobile nav.
- FAQ is a real disclosure (button + region, animated height) instead of `<details>`.
- Test wizard: questions enter from the direction of travel, spring progress bar; the
  three thank-you states draw a check.
- Hero crops (4:3, 1:1) from `scripts/images.py`, `<picture>` + media-scoped preloads.
- Tests: `motion.test.tsx` (server-visible reveals, disclosure semantics, counter format,
  page enter) — web 54 unit, e2e 9/9; Lighthouse `/` 90, `/megafertil` 91, a11y 100.

Fixed
- Global CSS was emitted twice by Vike (static asset + page chunk CSS); now imported as
  `?url` assets from `+Head`, one copy per page.

## Design pass 2 — typography, palette, layout, copy (2026-09-21)

Owner verdict after the design iteration: the site still reads as generated. Audit
first (`docs/DESIGN_AUDIT.md` §10, twelve tells with file/line), then in order:
typography, colour, layout, copy, detail, motion. Visual and copy pass only: no new
features, stack unchanged, slugs / nav / form labels / test ids / events frozen.

Changed
- Type: Piazzolla (display, static 500) + Onest (text, 400–700), self-hosted subsets
  built by `web/scripts/fonts.py` (57 kB), metric-matched local fallbacks; scale
  15 · 17 · 20 · 24 — 32 · 44 · 64/72, 62ch measures. Manrope removed.
- Colour: warm paper, indigo-black ink, the packaging indigo as the only accent, gold as
  the supporting tone; radii by role (6 / 10 / 14 px). No washes, no ramps.
- Layout: `Section` with `space`, `layout="split"` and `tone="ink"`; editorial heroes
  with the photo bleeding to the edge; labelled rows, staggered numbered list, fact
  strip, split FAQ; one full-bleed dark band per page; no photo twice per page.
- Copy (ru, uz): plain and specific from the KB's own numbers; one label per intent;
  Uzbek apostrophes normalised; typographic spacing around dashes.
- Detail: decorative icons removed, eyebrows removed, buttons lift by shadow, one focus
  ring; motion = hero entrance + two staggered reveals, all CSS, reduced-motion safe.
- `web/scripts/lighthouse.mjs` (mobile Lighthouse over Playwright's Chromium);
  `blocks.test.tsx` for the audience rows, stagger indices, fact strip and section
  rhythm (web 47 unit, e2e 9/9). Lighthouse `/` and `/megafertil` 91 / 100 / 100 / 100.

Fixed
- The hero image preload named the wrong photo on both pages (a second 62 kB image
  before LCP).

## Design iteration — website, CRM UI, admin (2026-09-21)

Owner decision 2026-09-20 after Phase 3b-2a was built: a design pass with
`design-taste-frontend` as the only design authority (Redesign - Preserve), audited
first (`docs/DESIGN_AUDIT.md`, captures in `web/e2e-shots/`).

Added
- `ProductBlock`: the product story as admin-approved data (mechanism, 14 components,
  folic acid vs Quatrefolic, men / women / couples, course, safety), seeded from verbatim
  KB answers with their Q numbers; `couples` (tier-3 claim) and `dose` (KB contradiction)
  stay unapproved for the client; `blocks` in `GET /api/public/content/product`;
  `/megafertil` renders the story with Q-chips, the home page shows the mechanism strip.
  Seed reruns void an approval when the KB text behind it changed.
- Website: one display scale, section rhythm, tinted bands instead of card grids,
  CTA states, recomposed home (split hero, audience rows, mechanism band, numbered
  process, featured pack, trust band, FAQ) and product page (lead / columns / band
  sections, story, photo grid). Lighthouse mobile `/` 92, `/megafertil` 93, a11y / best
  practices / SEO 100. `web/scripts/shots.mjs` for before/after captures.
- CRM UI: site tokens (indigo, Manrope), skeleton loading, composed empty states, focus
  rings. Admin: one accent (indigo colour lock), manager columns and filters on leads and
  orders.

Fixed
- `.gitignore` `models/` also ignored `crm/website/models/`: the website models package
  is now committed (`/models/`).
- Seed: rule 7 enforced on the Russian path (a flagged or inactive KB source aborts the
  run); `source_kb` validated; reviewer notes kept on reruns.
- A midnight-fragile date filter test in `calls`.

## Phase 3b-2a — MegaFertil website (2026-09-20)

Plan
- Owner decision 2026-09-20: Phase 3b-2 starts on the client TZ (`TZ/TZ.txt`), split into
  3b-2a (website + CRM extensions, this milestone) and 3b-2b (site AI chat, Telegram sync,
  messaging, payments, ad analytics — later); the 2a / 3b-1 acceptance gate waived
  knowingly. Blueprint `plans/megafertil-website-3b-2a.md`, seven steps, one commit each.

Added
- `web/`: Vike (React 19 + TypeScript + Vite 7) site with a Hono server — SSR pages, uz
  default / `/ru` prefix, Tailwind v4 design system (packaging indigo, Manrope), Phosphor
  icons, i18next per locale. Pages: home, `/megafertil` (TZ §7 items 1–15, sections
  8–12 only when the material exists), `/test` (15-question wizard, autosave and resume,
  Ha/Yo'q, contact), `/consultation`, `/order` (packs, quantity, delivery, region,
  address, honeypot, live total or "price on request"), `/faq`, `/articles` and
  `/articles/<slug>`; sticky phone CTA bar; funnel events with utm attribution on every
  submission; `sitemap.xml`, `robots.txt`, canonical + hreflang, JSON-LD (Organization,
  Product, FAQPage, Article, BreadcrumbList), Open Graph image; CSP and security headers;
  only `/api/public/*` and `/media/*` proxied to the CRM.
- `crm/website/`: `SiteSettings`, `Product` / `ProductSection` (per-section approval) /
  `ProductVariant` / `ProductMedia`, `FAQ`, `Article` (bodies sanitised with `nh3`),
  `Review` (verified gate), `Visit` + `FunnelEvent` (funnel report in admin),
  `TestDefinition` (YAML, checksum, client approval) + `TestSubmission`, `Order`
  (price snapshot, manual status, manager notification). `Lead` pipeline
  `new → test_done → qualified → manager_contacted → order_placed → paid → delivered →
  repeat` (forward only, data migration), one lead per person, attribution fields.
- Public API `/api/public/` (no auth, per-address rate limits, honeypot): content,
  test sessions (verdict from `agent/rules` — the same routing engine as the voice
  agent), orders, events, callbacks; MinIO bucket `site-media` for uploads.
- `manage.py seed_website_demo [--approve]`: demo content from verbatim KB answers.
- Read-only `GET /api/ui/leads` and `/api/ui/leads/{id}` (submissions, orders).
- Django admin skinned with django-jazzmin (`crm/config/jazzmin.py`), owner request.
- Tests: CRM 179 (models/services, admin/media, public API, seed, leads UI API);
  web 38 unit + 9 Playwright on the compose stack incl. the acceptance smoke.
  Lighthouse mobile 92 / 94 performance, 100 / 100 / 100 elsewhere.

Open for the client / owner: prices and delivery terms, brand spelling, payment provider,
sign-off on the test definition and the product sections, the daily-dose regimen
(Q515 / Q511 / Q582–584 disagree), Uzbek copy review.

## Phase 0 intake — first phone recordings (2026-09-19)

Added
- `bench/prepare_recordings.py` (`python -m bench.prepare_recordings`): filename ↔
  phrase-id matching with a mismatch report, ffmpeg conversion to 16 kHz mono PCM-16
  with originals kept in `originals/`, and the quality report. `bench/audio_quality.py`:
  levels, clipping, noise floor / SNR, edge silence, verdict ok / listen / unusable;
  `check_audio` prints the same line. Tests on synthetic signals.
- RECORDING_PROTOCOL.md: "leave air around the phrase", the intake command; recordings
  folder gitignored (audio is never committed).

Result of the first batch (20 M4A from the owner's iPhone): all ids matched, no
clipping, 6 files clean, 13 start within 40–80 ms of the first word (whisper-small
spot check lost the first word on ru_08, ru_10, uz_03, uz_07), uz_04 too quiet.
Owner to re-record the six flagged files.

First benchmark pass (preliminary, clean only, 14 phrases, CPU): 14 usable WAVs copied
to `bench/audio/clean/`; the three STT candidates run through CTranslate2 int8 (the
two fine-tunes also through transformers fp32); `bench.stt.convert` fixed to write the
fast tokenizer; Piper denis/dmitri synthesised the 10 Russian answers; `bench.tts.blind`
prepared the blinded Russian listening pack. `bench/REPORT.md` has the tables and
preliminary recommendations: rubaistt for uz (22 % WER), turbo for ru (9.7 %),
rubaistt romanises Russian, Ovozify dropped, int8 hurts the small model. The `stt`
extra (transformers + CPU torch) is now part of the laptop sync.

## Phase 3b-1 — consultant CRM UI (2026-09-19)

Plan
- Phase 3b split into 3b-1 (consultant CRM UI, now) and 3b-2 (landing page, blocked on
  the client TZ); build order 3a → 1 → 2a → 3b-1 → 0 → 2b → 3b-2 → 4 → 5. CLAUDE.md
  §4/§5/§10/§11/§12 updated. `crm/API.md` moved to `docs/API.md`.

Added
- `crm-ui/`: React 19 + TypeScript + Vite 7 app — login, KB list (section / risk tier /
  needs_review / RU approval / uz_status / active filters, text or number search,
  counters), KB entry page (Russian read-only left, Uzbek editor right, save draft /
  approve UZ / approve RU / clear flag per permission, review note, audit history,
  previous/next by keyboard following the filter), calls list (date / language /
  outcome / escalation / recording filters, search) and call page (facts, audio
  player, intake, escalations, transcript with KB links, scores, latencies and stages).
  Russian strings in `src/i18n/ru.json`. Vite proxy to the CRM in dev.
- CRM UI API `/api/ui/` (`config/ui_api.py`): session + CSRF auth (`core/ui_auth.py`),
  `core/ui_api.py` (me / login / logout), `kb/ui_api.py` (meta, filtered list, numbers,
  entry, PUT uz draft, approve-uz, approve, clear-review), `calls/ui_api.py` (list,
  detail with turns/escalations/intake, recording stream). `core/pagination.py`.
- `KBEntry.review_note`, `KBReviewEvent` audit rows written by the model methods
  (`save_uz_draft`, `approve_uz`, `approve`, `clear_needs_review`), permission
  `kb.draft_uz_kbentry` (consultant group), `core.roles.role_of`; admin shows the note
  and the event log; ingest fills the notes (`REVIEW_NOTES`); migrations `kb 0004`,
  `kb 0005` (back-fill). Russian catalogue extended.
- Infra: `infra/crm-ui.Dockerfile`, `infra/crm-ui.nginx.conf`, compose service `crm-ui`
  on `CRM_UI_PORT` (8080).
- Tests: `core/tests/test_ui_auth.py`, `kb/tests/test_ui_api.py`,
  `calls/tests/test_ui_api.py` (permissions on every endpoint, CSRF, filters, actions,
  audit, recording ranges); `crm-ui/src/**/*.test.tsx` (EntryEditor, Transcript);
  `crm-ui/e2e/smoke.spec.ts` (Playwright, compose stack, restores the entry).
- Docs: `docs/API.md` "CRM UI API", README Phase 3b-1 section, DECISIONS rows.

Verified on the compose stack: the smoke passes for consultant → draft → admin →
approve → list status, and for call #9 (recording plays, Q79 link lands on the entry);
call #6 (Phase 1 text session) has no recording, the page says so.

## Phase 2a — voice plumbing on CPU, Russian (2026-09-19)

Plan
- Phase 2 split into 2a (plumbing, CPU) and 2b (performance, GPU); build order
  3a → 1 → 2a → 0 → 2b → 3b → 4 → 5. CLAUDE.md §3/§11/§12 updated.

Added
- `agent/voice/`: Pipecat 1.11 pipeline (`session.py`), transports (`local` mic/speakers,
  `wav` scripted caller + captured output), `stt.py` (faster-whisper small int8, language
  ID ru/uz, domain prompt, streaming partials; `ScriptedSTT` test double), `tts.py`
  (Piper `ru_RU-denis-medium` in-process; `ToneTTS` test double), `vad.py` (Silero +
  standalone segmenter), `dialogue.py` (controller glue, language policy, Uzbek branch,
  sentence ledger, speech tracker, voice sink), `recording.py` (2-channel WAV),
  `stages.py` (per-stage timing), `frames.py`, `python -m agent.voice` CLI.
- Plumbing fixtures `agent/voice/fixtures/` (Piper-synthesised caller lines + the session
  script) with a README stating they are never a benchmark input; `make_fixtures.py
  --check` validates them against the pipeline's whisper.
- CRM: `Turn.stages_json` (+ API `stages`, admin column), `KBEntry.uz_status` with
  `uz_approved_by/at`, `kb.approve_uz_kbentry` (admin only), admin filter + action,
  Uzbek search/count/speakable gating; migrations `calls 0002`, `kb 0003`; ru catalogue.
- Controller: additive `language_unavailable()`; sinks accept `stages` / `recording`;
  `CRMSink` uploads the recording with the finish; `phrases.yaml` `language_unavailable`.
- `ru` lexicon: partner age also matches "мужа 35" (what the STT returns for "мужу 35").
- Tests `agent/tests/voice/`: assembly + transport swap, VAD segmentation on a synthetic
  file, scripted WAV session (turn flow, stages, recording lifecycle, sink), barge-in
  timing at real-time speed (187 ms measured, 300 ms budget), CRM sink with stages and
  multipart recording + interrupted re-post, Uzbek branch, language policy; opt-in
  `VOICE_MODELS=1` automated session with the real CPU models (`voice_models` marker).
  CRM: `uz_status` gating (model, admin, API, retrieval, ingest), turn stages API.
- `pyproject`: `voice` extra (`pipecat-ai[silero,whisper,local]`, `piper-tts`);
  `bench/LICENSES.md` rows for faster-whisper-small (MIT), piper-tts 1.8 (GPL-3.0,
  server-side only), PyAudio, onnxruntime.

Verified: the automated fake-LLM session through the WAV transport with real
faster-whisper + Piper reaches RECOMMEND_PRODUCT with Q79 spoken, answers the product
question from Q512, is interrupted mid-verdict, closes with Q9, and produces the stereo
recording with stage latencies on every turn. CPU baseline recorded in DECISIONS.

## Phase 1.1 — corrections after the Phase 1 review (2026-09-18)

Changed
- CLAUDE.md synced to the code: §9 says 9 sections; §8 documents the calibrated fusion
  (COS_LO 0.86 / COS_HI 0.965, coverage lexical, noisy-OR) with pointers to
  `crm/config/settings.py`, `crm/kb/retrieval.py`, `agent/config.py`; §7 rewritten.
- Routing overlap resolved (owner decision, client to confirm): no hard-stop condition
  appears in a routing row. Old row 3 deleted, row 2 = varicocele grade 2–3 only, rows
  renumbered 1–6. Every hard-stop has a `specialist_hint`; the escalation line names the
  specialist via Q77 (andrologist) / Q78 (reproductologist) / Q43 (none) before the
  same-day callback. `routing.yaml` v2, `routing.py` (`specialist_lines`,
  `Decision.specialist_hint`), `hard_stops.specialist_hint`, controller, phrases.
- Rephrase is opt-in (`--rephrase` / `AGENT_REPHRASE=1`; default verbatim in every
  backend), documented as not validated for production. Every QA answer is wrapped:
  acknowledgement + verbatim entry + follow-up, in one traceable turn.
- `POST /api/kb/search` returns `cosine`; diagnostic `include_review` flag (API.md).

Added
- `agent/tests/retrieval/regression.yaml` (99 caller-style paraphrases, 6 needs_review
  topic cases, 10 out-of-KB) + opt-in live test (`-m regression`, `KB_REGRESSION=1`)
  printing top-1 accuracy, band distribution, false answers and misses; floors pinned to
  the baseline (84.8 % top-1, 2 false answers, 7/10 out-of-KB below COS_LO — DECISIONS).
- Persona p33 (blocked tubes given as the diagnosis answer → ESCALATE_HUMAN,
  reproductologist, Q78); hard-stop personas assert the hint and that the specialist is
  named before the callback; `AGENT_REPHRASE=0` in `.env.example`.
- Tests: 364 collected (362 pass, 2 opt-in skips: PostgreSQL search, live regression),
  91 % coverage, ruff clean.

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
