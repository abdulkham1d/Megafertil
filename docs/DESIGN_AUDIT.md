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

## 10. Audit 2 — "it still reads as generated" (2026-09-21, owner request)

Owner verdict after the design iteration: the site still looks AI-generated. Second pass
with the owner's checklist (centered hero + gradient blob, three equal cards, icon fonts
everywhere, indigo/purple, one sans at every weight, uniform rounded-2xl, emoji, equal
section rhythm, stock phrasing). Captures: `web/e2e-shots/audit2-before/` (before) and
`web/e2e-shots/after-D/` (after, plus `_ba-*.png` side-by-side composites).

Not present: gradient blob, lucide, Inter, emoji-as-icons, centered hero, dark mode.

| # | Tell | Where it was | Resolution |
|---|---|---|---|
| 1 | One geometric sans (Manrope) at every weight; extrabold/bold/semibold/medium 6/25/22/11 uses | `styles.css`, `Header.tsx`, `PackCards.tsx`, `AudienceBlock.tsx` | Two faces: **Piazzolla** (display, static 500) + **Onest** (text, 400–700); weights 500/600 only, extrabold gone |
| 2 | Nine Tailwind sizes 2–4 px apart (12…36) + 34/40/44 display; h1 44 px; no measure | `styles.css`, `megafertil/+Page.tsx` | Scale 15 · 17 · 20 · 24 (sans) — 32 · 44 · 64/72 (display); body 17 px / 1.6; `max-w-[62ch]` measures; letter-spacing only on display sizes |
| 3 | Indigo on everything; canvas and ink both indigo-tinted; 9-step `brand-*` ramp, lavender washes | `styles.css`, `Faq.tsx`, `PackCards.tsx`, `Header.tsx` | Paper `#f6f3ec` / ink `#1b1826`; the packaging indigo only on buttons, links, focus and numerals; gold as the single supporting tone (Premium mark, current-nav rule); `accent-tint` only for selected states |
| 4 | One radius (16 px cards/photos/bands, 12 px controls, 9 pills) | `styles.css`, `consultation/+Page.tsx` | Radii by role: controls 6, cards 10, photos 14, pills only for the category chips |
| 5 | Identical section object, striped plain/tinted by `i % 2`; nothing full-bleed | `Section.tsx`, `megafertil/+Page.tsx` | `Section` gets `space` (48/72 · 64/112 · 96/160 px), `layout="split"` (title beside content) and `tone="ink"` (one full-bleed dark band per page: the mechanism story) |
| 6 | Hero = headline + sub + two equal buttons, photo in a rounded box, on both pages | `index/+Page.tsx`, `megafertil/+Page.tsx` | Home: headline across, lead + one button + text link + fact line in a 4/8 grid, photo bleeding to the right edge. Product: photo bleeding to the left edge, name, tagline, button + link, a fact list (maker · packs · form) |
| 7 | Same box-on-table photo twice in one scroll | `index/+Page.tsx`, `AudienceBlock.tsx` | Hero takes the 180-lifestyle shot, the audience block the 45-capsule pack, the product hero the pack shot; each photo once per page |
| 8 | Template units: 2×2 numbered grid, two pack cards, 3-col footer, empty "Trust" section | `ProcessSteps.tsx`, `Footer.tsx`, `index/+Page.tsx` | Numbered list with display numerals, staggered; featured pack with an ink border; fact strip (`dl`, rules above and below) instead of a titled section; footer = wordmark + two link columns + contacts |
| 9 | Decorative icons on list rows, mixed weights | `AudienceBlock.tsx`, `TrustBlock.tsx` | Removed; Phosphor stays only for functional icons (menu, stepper, check) at one weight |
| 10 | Uppercase tracking-wide eyebrows | `Header.tsx`, `ArticleCard.tsx`, `@slug/+Page.tsx` | Only the "Premium" wordmark suffix keeps caps; article category is a normal meta line |
| 11 | Stock copy ("Подготовка к планированию ребёнка — для вас обоих", "Персональный результат", "Доверие", "Подробнее" ×4, "Реальные истории клиентов") | `ru.json`, `uz.json` | Rewritten with the KB's own facts: three capsules a day (Q72), 400 mcg Quatrefolic (composition), 3–6 months (goal), 15 questions, packs from the API; one label per intent; uz apostrophes normalised to U+02BB/U+02BC; no-break space before em dashes |
| 12 | One generic fade-up, no hero entrance, `active:scale` on every button, RadioCards override the focus ring | `styles.css`, `RadioCards.tsx` | Hero: lead, actions and fact line enter with a 50 ms stagger (300 ms, 12 px, the h1 stays static for LCP); two section reveals (process list, audience blocks) staggered 50–60 ms; buttons lift by shadow, press by colour; one global focus ring |

Copy facts the client still owes (no claim was invented; the copy avoids them):
- an ingredient count (the composition section lists 17 substances, the "who" section
  adds iodine — contradiction, so the copy names substances instead of counting);
- capsules per pack per day (the `dose` block is held back — the copy never says
  "N days" for a pack);
- prices and delivery terms (cards say the manager confirms the price).

Fonts: `web/scripts/fonts.py` builds `web/src/fonts/` from the OFL packages (static
Piazzolla 500, Onest 400–700, per-script subsets, 57 kB for all four files) and prints
the metric overrides for the local fallbacks (`size-adjust`, `ascent-override`,
`descent-override`) so the swap moves nothing. Lighthouse mobile after: `/` 91 / 100 /
100 / 100, `/megafertil` 91 / 100 / 100 / 100 (LCP 3.0 s, CLS 0), e2e 9/9, web 47 unit.

## 11. Design pass 3 — motion (2026-09-21)

Owner: "still AI-generated and boring, no motion designs, ui-ux-pro-max not used". Motion
adopted on the owner's decision (DECISIONS 2026-09-21); ui-ux-pro-max consulted (style
"Exaggerated minimalism / Editorial", its animation rules; its palette and font proposals
rejected as brand mismatches). What moves now, all transform/opacity, all under the OS
reduced-motion setting, all server-visible:

| Where | Motion | Why it is not decoration |
|---|---|---|
| Hero (home, product) | headline static; lead → actions → fact line stagger 70 ms; photo settles from 1.04 and drifts ±20 px with the scroll | reading order = appearance order; the LCP element never fades |
| KB figures (home) | four figures count up on first view | the numbers are the page's argument |
| Sections | editorial running number "01…05"; content reveals once when it scrolls in (block or 50 ms stagger) | rhythm for a long page |
| Process list | items enter one by one while a hairline draws down past the numerals | the line is the sequence |
| FAQ | disclosure with animated height, "+" rotates to "×" | state change is continuous, not a snap |
| Sticky bar (phone) | slides in with a spring after the hero | the first screen is the headline and the photo |
| Mobile nav | height + staggered links | spatial continuity from the toggle |
| Test wizard | next question enters from the side you move to; progress bar springs | direction = navigation direction (ui-ux-pro-max `navigation-direction`) |
| Thank-you states | a check draws itself | completion feedback |
| Pack cards | lift 4 px on hover | affordance |

Not animated on purpose: buttons (CSS states only), the headline, the photos' opacity,
anything infinite. Bundle cost +16 kB gz critical, +13 kB gz lazy; Lighthouse `/` 90,
`/megafertil` 91 after the CSS de-duplication and hero crops recorded in DECISIONS.
Recording: `web/e2e-shots/after-E/video/home-motion.mp4`.

## 12. Light and dark (2026-09-22)

Owner: "appear Light mode and make sure that we can change it throughout the Website and
admin also CRM". One switch per surface, the OS preference until it is used.

| | Site (`web/`) | Consultant UI (`crm-ui/`) | Admin (jazzmin) |
|---|---|---|---|
| Switch | sun / moon in the header | text button in the top bar | palette icon in the navbar (Light / Dark / Auto) |
| Stored in | first-party `theme` cookie | `localStorage` | `localStorage` (jazzmin) |
| Applied | server-rendered `<html data-theme>` — no flash, no inline script (CSP) | script in `index.html` before first paint | jazzmin's own head script |
| Default | OS preference | OS preference | OS preference ("auto") |

What the dark theme changes, and what it deliberately does not:

- Paper is a near-black with the brand's indigo cast (`#14121c`), never `#000`; ink is a
  warm off-white, never `#fff`.
- The accent splits in two: `accent` (text, links, focus) becomes the lighter indigo
  `#b9acf1` — the packaging indigo reads 2.4:1 on a dark page — while filled controls keep
  a solid indigo `#6553d6` with a white label, so a button never turns into a pale slab.
- The inverted band (`bg-ink text-paper` before) became its own `band` / `on-band` pair.
  Flipping with the page would have turned a dark editorial band into a white one; now it
  is a slightly raised dark surface in dark mode and the same ink band in light.
- Photos, the gold "Premium" mark and every layout decision are untouched.
- Contrast (AA, measured): ink 16.1:1, ink-soft 11.0:1, muted 6.5:1, accent 9.0:1, band
  text 14.1:1, gold 7.2:1; input borders 3.8:1 and the filled button 3.3:1 against the
  page (WCAG 1.4.11 for UI boundaries).

## 13. Audit 3: section 11.B redesign audit (2026-09-22, owner: "the website is ugly")

Rulebook: tasteskill v2 (`.claude/skills/design-taste-frontend/SKILL.md`), sections 11, 9.G, 14.
The brief asked for v1, but only v2 has the redesign protocol (see the prompt-optimize note in
this session). Method: fresh captures of every page in light and dark, phone and desktop
(`web/e2e-shots/redesign-before/`). Three independent auditors (code, visual, inventory) and one
adversarial verifier. Every finding with file:line is in **`docs/DESIGN_AUDIT_13_FINDINGS.md`**.

**Result: 99 confirmed (22 fail, 48 major, 29 minor), 6 refuted.**
Three passes changed tokens, faces, palette and motion (levers 1-4). They left the page
*structure* alone, and the structure is what reads as templated.

### 13.1 The three ugliest screens

1. **Product page, desktop** (`product-ru-desktop.png`, the same structure on the phone). 9,768 px tall,
   15 blocks, six of them the same "display title left, prose right" split. There are nine consecutive
   text-only sections (about 6,000 px) between the hero photo and the pack cards. "Q72" chips are shown
   to shoppers, and some paragraphs appear twice. It reads as a document, not a product page.
2. **Home, phone, Uzbek** (`home-uz-fold.png`, the default language on the main device). The serif
   h1 runs 4 lines and "rejalashtirayotganlar" is cut at the right edge. A 29-word subtext, the CTA and
   a fact strip fill the fold, so the product photo starts at y=778 of 844 (a 66 px sliver). The
   first screen has no visual.
3. **Home, desktop, Russian** (`home-ru-desktop.png`). The nav wraps onto two lines, the sections
   carry running numbers 01-05, and a 4-column stat strip is followed by three sections in the same
   split layout. The price-less pack cards read as wireframes, the trust strip says almost nothing,
   and the footer contacts are empty.

### 13.2 Fails (pre-flight blockers), deduplicated

| # | Finding | Rule | Where |
|---|---|---|---|
| 1 | uz home h1 clipped at 390 px (437 px word in a 358 px box, hidden by overflow-x-clip); h1 is 4 lines on phones | 4.7, 3.E | `web/src/styles.css` .display-1, `pages/index/+Page.tsx` |
| 2 | Hero subtext 24-29 words, 6 lines (cap 20 words, 4 lines) | 4.7 | `i18n/*.json` home.hero.sub |
| 3 | Fact line with two middle dots under the home CTAs; a 5-element hero stack on the product page | 4.7, 9.F | `pages/index/+Page.tsx:48-50`, `pages/megafertil/+Page.tsx:93-114` |
| 4 | Section running numbers "01".."05" (5 on home, cap 3) | 9.F, 4.7 | `components/Section.tsx` index prop |
| 5 | Split header with text only in the right column, used 6x on product and 3x on home | 4.7 | `Section.tsx` layout="split" |
| 6 | Layout-family repetition: 7 of 15 product sections look the same | 4.7 | `pages/megafertil/+Page.tsx` |
| 7 | Desktop nav wraps to two lines (ru at 1280, uz at 1024) | 4.7 | `components/Header.tsx` |
| 8 | `window.addEventListener("scroll")` + scrollY in state | 5.D | `components/StickyCta.tsx:14-18` |
| 9 | Duplicate CTA intent (nav/sticky "Бесплатный тест" vs "Пройти бесплатный тест"; three callback labels) | 4.5 | `StickyCta.tsx`, `i18n` cta.* |
| 10 | Em/en dashes in our own copy: 29 in each locale file (24 em, 5 en), plus client KB text and the test option labels | 9.G | `web/src/i18n/*.json` |
| 11 | **The headline states a daily dose the KB contradicts** ("three capsules a day"; Q72 is about absorption, Q511 implies six a day, Q515 says one or two) | 4.9, **CLAUDE.md rule 7** | `i18n` home.hero.headline, home.numbers |

Two more findings are not visual but come first:
- **The hero lead and CTAs ship `opacity:0` in the server HTML** (`initial="hidden"` on the hero
  stagger). They appear only after the lazy motion chunk loads, so with JS slow or off the hero has
  no button. This corrects section 11 ("all server-visible"): that held for `Reveal`, not for the
  hero.
- **Uzbek pages show Russian KB text under Uzbek headings** (48 lines of Russian on `/megafertil`
  in Uzbek, product blocks and FAQ). CLAUDE.md
  section 9 says only approved Uzbek text is shown. This needs one content-state rule (13.6).

### 13.3 Patterns to preserve

1. The client product photography, and the product-page hero composition (photo bleeding off the left,
   name, CTA and facts on the right). It is the strongest screen; use the photo more and earlier.
2. One filled indigo CTA per view; the indigo #3f2f9f as the only accent (packaging).
3. Onest body text (about 17 px / 1.6, 62ch measure), clear h1 > h2 > h3, no icon clutter, no emoji,
   no gradients.
4. The FAQ accordion and the order / consultation forms: labels above inputs, clear selected state,
   calm and functional.
5. The single ink band as the page's one deliberate inversion (4.11 allows one), and the dark-theme
   plumbing: server-rendered, no flash, off-black.

### 13.4 Dials

Inferred today: DESIGN_VARIANCE about 4 (one 4/8 grid repeated), MOTION_INTENSITY about 4 (as
implemented), VISUAL_DENSITY about 3 by spacing but about 7 by text volume. DECISIONS disagree with
each other (rows 109 and 135) and pass 3 never updated the dial. The target is set in Step 2.

### 13.5 SEO baseline (must not regress) and gaps

Routes, titles, H1s, canonical and hreflang pairs, JSON-LD types and sitemap entries are listed per
locale in the inventory notes of `DESIGN_AUDIT_13_FINDINGS.md`; section 7 still holds. Gaps found:
no `og:locale:alternate`; og:image and the Organization logo are the same lifestyle photo (no logo
asset); no `favicon.ico` or `apple-touch-icon`; the sitemap has no `xhtml:link` hreflang alternates;
Uzbek pages with mostly Russian bodies under `hreflang=uz`. Core Web Vitals: LCP on /megafertil
was 3.0 s (target 2.5 s), and it has not been re-measured since the dark theme.

### 13.6 Conflicts that need an owner decision (Step 2)

1. **Serif display** (4.1 discourages serif; CLAUDE.md section 4 names Piazzolla). TZ 19 asks for
   "premium + medical + modern + technological", not editorial, and the packaging sets MEGA FERTILE in
   a heavy sans.
2. **Palette** (4.2 bans warm paper #f6f3ec + ochre/gold #8a5a0b as the default premium palette). Keep
   the indigo; move the neutrals?
3. **Dashes** (9.G is binary) vs Russian grammar and verbatim client text (KB answers, FAQ, the
   client-approved test option labels "18–24").
4. **Imagery** (4.8 says image generation first) vs TZ 8 "real photos" and CLAUDE.md rule 7.
5. **Hero buttons**: 4.7 allows 1 primary + 1 secondary; TZ 3 wants test + AI consultation + order.
6. **CTA labels**: one label per intent vs the frozen nav labels.
7. **KB chips** on the public site (traceability vs consumer copy).
8. **Uzbek content state**: hide unapproved blocks, show Russian labelled, or keep uz pages minimal.
9. **Dose**: the client's answer to Q72 / Q511 / Q515 drives the headline.
10. **Dark indigo pair** (#6553d6 fill, #b9acf1 text) as the rendering of the brand indigo.
11. The FAQ changed from `<details>` to a JS accordion (pass 3) without that being recorded as an
    override of the section 4 preserve rule.

### 13.7 Missing from the site that the TZ asks for (not design tells, content)

TZ 8 trust: certificates, documents, production and raw-material information, expert materials,
verified reviews, video (all owed by the client; only "maker" exists). TZ 19 "neat infographics":
none (the figure strip is the only attempt). The 3-capsule mechanism and the components are explained
in prose only. This is the biggest non-generative lever.

### 13.8 Superseded statements

Section 9 ("light theme only", "no animation library", "em dashes allowed") is outdated since
design passes 3 and the themes. Section 11's "all server-visible" is corrected above. The DECISIONS
precedence rows 109 (ui-ux-pro-max above the taste skill) and 135 (taste skill only) contradict each
other; Step 2 records one.

**Step 1 stops here.** Step 2 (mode, Design Read, dials, levers in order) waits for the owner's
answers to 13.6. The implementation plan is `plans/megafertil-finish.md` (workstream R).
