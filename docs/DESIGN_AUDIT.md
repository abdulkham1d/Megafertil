# Design audit — MegaFertil website, CRM UI, admin (2026-09-20)

Skill: `design-taste-frontend` §11.B, mode **Redesign - Preserve** (owner decision
2026-09-20). Captures: `web/e2e-shots/audit-before/` (`node web/scripts/shots.mjs
audit-before`; phone 390×844 + desktop 1280×800, uz + ru, plus CRM UI and admin).
Every finding below was checked against those captures or the source, not assumed.

## 1. Brand tokens (extracted, `web/src/styles.css`)

| Token | Value | Verdict |
|---|---|---|
| Primary | indigo scale, `--color-brand-600: #3f2f9f` (packaging colour), 50…900 | keep (LILA RULE override: the brand *is* indigo) |
| Accent | amber `#e09a1f` / text `#8a5a0b`, used only for the "Premium" badge | keep as the single second colour, do not spread it |
| Neutrals | `--color-ink #17142e`, `ink-soft #3d3a58`, `muted #6a6884`, `line #e4e3ee`, `canvas #f6f6fa`, `surface #fff` | cool, unified, one family: keep |
| Type | Manrope Variable 200–800, Cyrillic + Latin subsets self-hosted | keep (not Inter, not a serif) |
| Radii | card 16 px, controls 12 px, language switch pill | one documented system: keep |
| Icons | Phosphor (duotone in the how-it-works strip) | keep, one family |
| Shadows | none (borders only) | keep |
| Motion | CSS reveal (opacity/translate, IntersectionObserver), no library | keep, extend within MOTION 3–4 |

## 2. Information architecture (frozen)

`/` · `/megafertil` · `/test` · `/consultation` · `/order` · `/faq` · `/articles` ·
`/articles/<slug>`, `/ru` prefix for Russian. Primary nav: Препарат · Бесплатный тест ·
Консультация · Полезные статьи · Вопросы и ответы + language switch + "Заказать".
Conversion paths: test → Ha → contact; order form; callback. All slugs, nav labels,
form field names, `data-testid`s and funnel event names stay as they are (skill §11.F,
the Playwright smoke pins them).

## 3. Content blocks — doing work vs filler

| Page / block | Verdict | Note |
|---|---|---|
| Home hero (split, photo, 2 CTAs) | works | Fits the phone fold since Step 5; headline 4 lines at 390 px (borderline vs skill §4.7 "max 2 lines" which is a desktop rule; desktop = 3 lines, too many) |
| Home "Для кого" (3 equal cards, last one inverted) | **AI tell** (§9.C three-equal-cards) | The content (men / women / couples) is real; the layout is the default |
| Home "Как это работает" (4 icon columns) | filler-ish | Correct steps, generic 4-column icon strip |
| Home "Упаковки" (2 cards, price on request) | works | Prices missing is a client decision, not design |
| Home "Доверие" (photo + 2 fact cards) | thin | Only two facts exist today; cards for two lines of text is the wrong container |
| Home "Частые вопросы" (accordion) | works | ru only until Uzbek FAQ exists |
| Product hero | works | Same composition as the home hero → §4.7 repetition across pages is not a rule, but the two pages open identically |
| Product sections 1–6 (KB text) | works, plain | Six long-paragraph sections in a row: the same layout family repeated 5× (§4.7 Section-Layout-Repetition) |
| Product packs / FAQ / photos | works | Photos section = the same three photos as elsewhere |
| Trust block | thin | see home |
| Final CTA card (dark indigo) | works | Only place the page inverts (§4.11 allows one deliberate block) |
| Test wizard, order form, FAQ, articles, consultation | work | Product UI: outside the skill; keep, polish type/spacing only |

**The real gap (owner's brief):** the product page *shows* the product (name, photo,
composition list) but never explains *how it works*, *what each component does*,
*why Quatrefolic instead of folic acid*, *what changes for men vs women*, *how long
the course is*. All of that exists in the KB (Q72, Q213, Q179, Q230, Q239, Q124,
Q125, Q129, Q130, Q151, Q168, Q175, Q161, Q224, Q174, Q225, Q162, Q163, Q123,
Q226, Q3, Q451, Q616, Q169, Q14, Q122, Q128) and is not on the site.

## 4. Patterns to preserve

- Split hero with the real product photo, headline + one primary + one secondary CTA.
- Phosphor duotone icons, indigo-50 tinted circles.
- Native `<details>` FAQ accordion.
- The dark-indigo closing CTA card.
- Copy voice: plain, short sentences, no superlatives (rule 7 shaped it).

## 5. Patterns to retire (AI tells found)

| Tell | Where | Fix (lever) |
|---|---|---|
| Three equal feature cards | home "Для кого" | asymmetric trio or one composed block (lever 5) |
| Same layout family 5× in a row | product sections 1–6 | alternate families: text column, 2-col component grid, comparison pair, stat-free "course" strip (lever 5 + Part A) |
| Cards used for two short facts | trust block (home + product) | plain typographic list on a tinted band, no cards (lever 2/5) |
| Generic 4-icon "how it works" | home | numbered vertical steps on desktop with the photo, or a two-column composition (lever 5) |
| Identical hero on home and product | `/megafertil` | product hero becomes the "explain" hero: photo + the 3-capsule statement (Q72) as subtext |
| Eyebrows | 3 total (header badge, article category ×2) across ~14 sections | within the cap (≤ ceil(14/3) = 5); keep |
| Em dashes | 14 in `ru.json`, 13 in `uz.json`, 0 in code strings | exempt: Russian/Uzbek typography; skill §9.G applies to new English/code strings only |
| Duplicate CTA intent | "Заказать" ×8, "Пройти бесплатный тест" ×7 on the site, one label per intent | passes: one label per intent everywhere |
| Div-based fake UI, gradients, glows, scroll cues, version labels, locale strips, decorative dots | none found | — |
| Photo section repeats the hero photo | product "Фото" | keep the three client photos, drop the duplicate of the hero shot from the grid |

## 6. Dial reading of the current site

`DESIGN_VARIANCE 4` (symmetric grids, equal cards) · `MOTION_INTENSITY 2` (reveal
fade only) · `VISUAL_DENSITY 4`. Skill §1.A for "redesign – preserve": match variance
(+ intent-driven asymmetry where a block is rebuilt), motion +1, density match.

## 7. SEO baseline (must not regress)

| Page | Title (uz) | Canonical | hreflang | og:type / image | JSON-LD |
|---|---|---|---|---|---|
| `/` | MegaFertil — farzand rejalashtirayotganlar uchun | `https://megafertil.uz/` | uz, ru, x-default | website / og.jpg | Organization |
| `/megafertil` | Mega Fertile Premium — tarkibi, qo‘llash, savollar | …/megafertil | ✓ | product / og.jpg | Product, BreadcrumbList, Organization |
| `/faq` | Savol-javob — Mega Fertile Premium | ✓ | ✓ | website | Organization (+ FAQPage when entries published) |
| `/articles` | Foydali maqolalar — erkak va ayol fertilligi | ✓ | ✓ | website | Organization |
| `/articles/<slug>` | article title | ✓ | ✓ | article / cover | Article, BreadcrumbList, Organization |
| `/test`, `/order`, `/consultation` | page titles | ✓ | ✓ | website | Organization |

`sitemap.xml` (static × locales + articles), `robots.txt` with the absolute sitemap URL.
Lighthouse mobile 2026-09-20: `/` 92 / 100 / 100 / 100, `/megafertil` 94 / 100 / 100 / 100.
`/ru/` (trailing slash) 301s to `/ru`: fine.

## 8. CRM UI (`crm-ui/`) and admin — outside the skill's scope, levers 1–3 only

- CRM UI: neutral grey canvas, blue `#2563eb`-ish buttons (not the brand indigo), 13 px
  dense type, panels with hairlines; the KB entry page is functional and readable. Gaps:
  no brand tokens, default blue accent, empty states are a bare sentence, focus rings
  are the browser default.
- Admin (jazzmin, since today): sidebar indigo, but jazzmin's flatly theme paints
  "Добавить" green and "Изменить" blue on the dashboard (three accents on one screen —
  §4.2 colour lock), the dashboard lists every model with equal weight, leads/orders
  lists lack the manager's columns (status, utm, region, amount) and filters.

## 9. Design Read and dials (proposed)

**Reading this as:** a redesign-preserve of a trust-first premium consumer site for
couples planning a child in Uzbekistan, with a calm, medical, plain-spoken language,
leaning toward Tailwind v4 + Manrope + the packaging indigo, real product photography,
and CSS-only motion.

`DESIGN_VARIANCE 6` · `MOTION_INTENSITY 3` · `VISUAL_DENSITY 4`
(variance +2 only inside rebuilt blocks: hero, audience, how-it-works, product story;
motion stays CSS transitions/reveals under `prefers-reduced-motion`; density unchanged).

Deviations from the skill, recorded in DECISIONS: light theme only (TZ §19, no dark
mode), em dashes allowed in Russian/Uzbek copy, no animation library, Higgsfield only
for decorative textures.
