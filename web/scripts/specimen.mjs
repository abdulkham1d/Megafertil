// Type and palette specimens for the R2 decisions 9 (display face) and 10 (palette), shown in
// docs/DESIGN_AUDIT.md 13.9. One self-contained HTML page per display face (the face for display
// sizes, Onest for text; today's palette beside the R2 proposal) plus a page comparing the faces,
// each rendered to PNG at 390 and 1280 wide in light and dark:
//   node web/scripts/specimen.mjs <fonts-dir>   -> web/e2e-shots/redesign-proposal/
// <fonts-dir> is a scratch `npm install --prefix <fonts-dir> @fontsource/geologica
// @fontsource/wix-madefor-display` (OFL files; never web/node_modules, never a CDN: rule 12).
// Piazzolla and Onest are the site's own files in src/fonts/. All copy is the site's: the hero,
// section titles and CTA labels from src/i18n/*.json, one KB paragraph from the public product
// API (E2E_BASE_URL, default http://127.0.0.1:8081; SPECIMEN_KB_BLOCK, default coq10).
// On the phone the text box is 358 px wide, as on the site (16 px gutters).
// Each page checks in the browser which characters of its display strings the face lacks (they
// fall back to Onest), and the script prints the WCAG contrast table for both palettes.
import { chromium } from "@playwright/test";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const WEB = join(dirname(fileURLToPath(import.meta.url)), "..");
const SITE_FONTS = join(WEB, "src", "fonts");
const OUT = join(WEB, "e2e-shots", "redesign-proposal");
const BASE = (process.env.E2E_BASE_URL ?? "http://127.0.0.1:8081").replace(/\/$/, "");
const KB_BLOCK = process.env.SPECIMEN_KB_BLOCK ?? "coq10";
const WIDTHS = { 390: 844, 1280: 900 };

/* R2 decision 10, a proposal only: cool clinical neutrals, the packaging indigo #3f2f9f as the
   one accent, gold kept for the PREMIUM suffix alone (no gold hairlines), the band a deep
   navy-indigo instead of ink, and the existing dark pair #6553d6 / #b9acf1. R4 fixes the final
   values with its contrast test. */
const PROPOSAL = {
  light: {
    paper: "#f4f5f7", surface: "#ffffff", ink: "#15161b", "ink-soft": "#43444d", muted: "#5f606b",
    line: "#e2e3e8", "line-strong": "#83858f", accent: "#3f2f9f", "accent-solid": "#3f2f9f", "on-accent": "#ffffff",
    band: "#211a57", "on-band": "#f4f5f7", "on-band-soft": "#bfbcdb", "on-band-accent": "#b9acf1", gold: "#8a5a0b",
  },
  dark: {
    paper: "#111216", surface: "#1a1b21", ink: "#eef0f4", "ink-soft": "#c5c8d1", muted: "#9a9daa",
    line: "#2a2c34", "line-strong": "#6c6f7c", accent: "#b9acf1", "accent-solid": "#6553d6", "on-accent": "#ffffff",
    band: "#1d1942", "on-band": "#eef0f4", "on-band-soft": "#bdbad6", "on-band-accent": "#c3b7f5", gold: "#c79a3f",
  },
};
const SWATCHES = ["paper", "surface", "ink", "ink-soft", "muted", "line", "line-strong", "accent", "accent-solid",
  "on-accent", "band", "on-band", "on-band-soft", "on-band-accent", "gold", "gold-soft"];
/* [text, background, WCAG minimum, what the pair is on the site] */
const PAIRS = [
  ["ink", "paper", 4.5, "body text"],
  ["ink", "surface", 4.5, "text on cards"],
  ["ink-soft", "paper", 4.5, "lead, secondary text"],
  ["muted", "paper", 4.5, "captions"],
  ["muted", "surface", 4.5, "captions on cards"],
  ["accent", "paper", 4.5, "links"],
  ["accent", "surface", 4.5, "links on cards"],
  ["on-accent", "accent-solid", 4.5, "primary button label"],
  ["accent-solid", "paper", 3, "primary button edge (1.4.11)"],
  ["line-strong", "surface", 3, "input border (1.4.11)"],
  ["on-band", "band", 4.5, "text on the band"],
  ["on-band-soft", "band", 4.5, "secondary text on the band"],
  ["on-band-accent", "band", 4.5, "links on the band"],
  ["gold", "paper", 4.5, "PREMIUM suffix"],
];

/* Uzbek Latin oʻ gʻ (U+02BB) and the tutuq belgisi (U+02BC): always part of the glyph check,
   whether or not the display strings above happen to contain them (rule 11). */
const UZ_APOSTROPHES = "ʻʼ";
const LADDER = [400, 500, 600, 700, 800];
const FACES = [
  { id: "piazzolla", family: "Piazzolla", role: "today, the reference", display: 500, wordmark: 500, ladder: [500],
    fallback: "Georgia, serif", license: "OFL-1.1, web/src/fonts/LICENSE-piazzolla.txt" },
  { id: "geologica", family: "Geologica", pkg: "geologica", role: "candidate 1", display: 600, wordmark: 700, ladder: LADDER,
    fallback: '"Onest", sans-serif' },
  { id: "wix-madefor-display", family: "Wix Madefor Display", pkg: "wix-madefor-display", role: "candidate 2", display: 600,
    wordmark: 700, ladder: LADDER, fallback: '"Onest", sans-serif' },
];

// ---- inputs -------------------------------------------------------------------------------

function fontsourceRoot(dir) {
  const root = [join(dir, "node_modules", "@fontsource"), join(dir, "@fontsource"), dir].find((d) =>
    FACES.every((f) => !f.pkg || existsSync(join(d, f.pkg, "package.json"))),
  );
  if (!root) throw new Error(`no @fontsource/geologica and @fontsource/wix-madefor-display under ${dir}`);
  return root;
}

/** The site's own subset ranges (src/fonts.css), so a candidate is cut like the site would cut it. */
function siteRanges() {
  const css = readFileSync(join(WEB, "src", "fonts.css"), "utf8");
  const range = (subset) => css.match(new RegExp(`onest-text-${subset}\\.woff2[^}]*unicode-range:\\s*([^;]+);`))?.[1];
  const ranges = { latin: range("latin"), cyrillic: range("cyrillic") };
  if (!ranges.latin || !ranges.cyrillic) throw new Error("unicode ranges not found in src/fonts.css");
  return ranges;
}

/** Today's palette, read from the tokens in src/styles.css (the light @theme and the dark block). */
function todayPalette() {
  const css = readFileSync(join(WEB, "src", "styles.css"), "utf8");
  const tokens = (block) => Object.fromEntries([...block.matchAll(/--color-([\w-]+):\s*(#[0-9a-fA-F]{6})\b/g)].map((m) => [m[1], m[2]]));
  const light = css.match(/@theme\s*\{([^}]*)\}/)?.[1];
  const dark = css.match(/:root\[data-theme="dark"\]\s*\{([^}]*)\}/)?.[1];
  if (!light || !dark) throw new Error("token blocks not found in src/styles.css");
  return { light: tokens(light), dark: tokens(dark) };
}

function copy(lang) {
  const j = JSON.parse(readFileSync(join(WEB, "src", "i18n", `${lang}.json`), "utf8"));
  return {
    brand: j.brand.site, headline: j.home.hero.headline, lead: j.home.hero.sub, test: j.cta.test, order: j.cta.order,
    section: j.home.how.title, intro: j.home.how.intro, faq: j.home.faqTeaser.title, faqAll: j.home.faqTeaser.all,
    step: j.home.how.steps[2].title,
  };
}

async function kbBlock() {
  const url = `${BASE}/api/public/content/product?lang=ru`;
  const res = await fetch(url).catch((e) => ({ ok: false, statusText: e.message }));
  if (!res.ok) throw new Error(`${url}: ${res.status ?? ""} ${res.statusText} (is the stack up? set E2E_BASE_URL)`);
  const block = (await res.json()).blocks?.find((b) => b.slug === KB_BLOCK);
  if (!block) throw new Error(`product block "${KB_BLOCK}" not found at ${url}`);
  return { title: block.title, text: block.text, kb: block.source_kb ?? [] };
}

// ---- contrast -----------------------------------------------------------------------------

function luminance(hex) {
  const n = parseInt(hex.slice(1), 16);
  const [r, g, b] = [n >> 16, (n >> 8) & 255, n & 255].map((c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function ratio(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
const fmt = (pal, [fg, bg, min]) => {
  if (!pal[fg] || !pal[bg]) return "n/a";
  const r = ratio(pal[fg], pal[bg]);
  return `${r.toFixed(2)}:1${r < min ? " FAIL" : ""}`;
};

function contrastMarkdown(today) {
  const head = "| Text on background | Use | Min | Today light | Proposal light | Today dark | Proposal dark |\n|---|---|---|---|---|---|---|";
  const rows = PAIRS.map((p) => `| ${p[0]} on ${p[1]} | ${p[3]} | ${p[2]} | ${fmt(today.light, p)} | ${fmt(PROPOSAL.light, p)} | ${fmt(today.dark, p)} | ${fmt(PROPOSAL.dark, p)} |`);
  return [head, ...rows].join("\n");
}

// ---- HTML ---------------------------------------------------------------------------------

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const dataUri = (file) => `data:font/woff2;base64,${readFileSync(file).toString("base64")}`;

function fontFaces(face, weights, fsRoot, ranges, withText = true) {
  const rule = (family, weight, file, range) =>
    `@font-face{font-family:"${family}";font-weight:${weight};font-display:block;src:url(${dataUri(file)}) format("woff2");unicode-range:${range}}`;
  const onest = withText ? ["latin", "cyrillic"].map((s) => rule("Onest", "400 700", join(SITE_FONTS, `onest-text-${s}.woff2`), ranges[s])) : [];
  const display = ["latin", "cyrillic"].flatMap((s) =>
    face.pkg
      ? weights.map((w) => rule(face.family, w, join(fsRoot, face.pkg, "files", `${face.pkg}-${s}-${w}-normal.woff2`), ranges[s]))
      : [rule(face.family, 500, join(SITE_FONTS, `piazzolla-display-${s}.woff2`), ranges[s])],
  );
  return [...onest, ...display].join("\n");
}

const vars = (pal) => Object.entries(pal).map(([k, v]) => `--${k}:${v}`).join(";");
const paletteCss = (cls, pal) => `.${cls}{${vars(pal.light)}}\n@media (prefers-color-scheme:dark){.${cls}{${vars(pal.dark)}}}`;

const BASE_CSS = `
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;font-family:"Onest",system-ui,sans-serif;background:#dcdde2;color:#15161b;-webkit-font-smoothing:antialiased}
@media (prefers-color-scheme:dark){body{background:#050608;color:#eef0f4}}
.top{max-width:1280px;margin:0 auto;padding:24px 16px 16px}
.top h1{margin:0 0 6px;font:600 1.25rem/1.3 "Onest"}
.top p{margin:2px 0;font-size:.9375rem;line-height:1.5}
.cols{display:grid;gap:16px;max-width:1280px;margin:0 auto;padding:0 0 32px}
@media (min-width:900px){.cols{grid-template-columns:1fr 1fr;padding:0 16px 32px}}
.pal{background:var(--paper);color:var(--ink);padding:28px 16px 32px;display:flex;flex-direction:column;gap:32px;min-width:0}
@media (min-width:900px){.pal{padding:36px 32px 40px}}
.pal-name{margin:0;font-size:.8125rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.wm{display:flex;align-items:baseline;gap:6px;font-family:var(--display);font-weight:var(--w-wordmark);font-size:1.375rem;line-height:1}
.premium{font-family:"Onest";font-size:.6875rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--gold)}
h1,h2{text-wrap:balance;hyphens:manual;margin:0}
p{text-wrap:pretty}
.display-1{font-family:var(--display);font-weight:var(--w-display);font-size:clamp(2.75rem,2rem + 4.2vw,5rem);line-height:1.02;letter-spacing:-.02em}
.display-2{font-family:var(--display);font-weight:var(--w-display);font-size:clamp(2.125rem,1.6rem + 2vw,3rem);line-height:1.08;letter-spacing:-.015em}
.display-3{font-family:var(--display);font-weight:var(--w-display);font-size:1.75rem;line-height:1.15}
@media (min-width:768px){.display-3{font-size:2rem}}
.lead{margin:20px 0 0;max-width:62ch;font-size:1.25rem;line-height:1.5;color:var(--ink-soft)}
@media (min-width:768px){.lead{font-size:1.375rem;line-height:1.45}}
.intro{margin:14px 0 0;max-width:52ch;font-size:1.0625rem;line-height:1.6;color:var(--ink-soft)}
.ctas{display:flex;flex-wrap:wrap;gap:12px;margin-top:28px}
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:48px;padding:12px 20px;border-radius:6px;font:600 1.0625rem/1 "Onest";text-decoration:none}
.btn-primary{background:var(--accent-solid);color:var(--on-accent)}
.btn-secondary{border:1px solid var(--ink);color:var(--ink)}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:24px}
.card h3{margin:0 0 10px;font-size:1.25rem;line-height:1.3;font-weight:600}
.card p{margin:0;font-size:1.0625rem;line-height:1.6;color:var(--ink-soft)}
.card p+p{margin-top:12px}
.card a{display:inline-block;margin-top:14px;font-weight:600;color:var(--accent);text-decoration:underline;text-underline-offset:.2em}
.band{background:var(--band);color:var(--on-band);padding:28px 16px;margin:0 -16px}
@media (min-width:900px){.band{margin:0 -32px;padding:36px 32px}}
.band p{margin:10px 0 0;color:var(--on-band-soft)}
.band a{display:inline-block;margin-top:14px;font-weight:600;color:var(--on-band-accent);text-decoration:underline;text-underline-offset:.2em}
.sw{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px 12px;font-size:.8125rem;line-height:1.3}
.sw div{display:flex;align-items:center;gap:8px;min-width:0}
.sw i{flex:none;width:28px;height:28px;border-radius:6px;border:1px solid var(--line)}
.sw b{display:block;font-weight:600}
.sw span{color:var(--muted)}
table{border-collapse:collapse;width:100%;font-size:.8125rem;line-height:1.3}
td,th{text-align:left;padding:5px 6px;border-top:1px solid var(--line)}
th{font-weight:600;color:var(--muted)}
td.fail{color:#b3261e;font-weight:700}
.theme-dark{display:none}
@media (prefers-color-scheme:dark){.theme-light{display:none}.theme-dark{display:block}}
.note{margin:0;font-size:.8125rem;line-height:1.4;color:var(--muted)}
.glyphs{font-weight:600}
.row{background:var(--paper);color:var(--ink);padding:28px 16px 32px;display:flex;flex-direction:column;gap:24px}
@media (min-width:900px){.row{padding:36px 32px 40px}}
.ladder{display:flex;flex-wrap:wrap;gap:8px 28px;font-family:var(--display);font-size:1.75rem;line-height:1.1}
.ladder small{display:block;font:500 .75rem "Onest";color:var(--muted)}
`;

/** In-page check: a display character the face lacks falls back, so its width changes with the fallback. */
const PROBE = `
(async () => {
  const faces = JSON.parse(document.getElementById("probe").textContent);
  await document.fonts.ready;
  const ctx = document.createElement("canvas").getContext("2d");
  const width = (font, ch) => { ctx.font = font; return ctx.measureText(ch).width; };
  const out = [];
  for (const f of faces) {
    for (const w of f.weights) {
      await Promise.all([document.fonts.load(w + ' 64px "' + f.family + '"', f.text), document.fonts.load('400 64px "Onest"', f.text)]);
      const missing = [], unverified = [];
      for (const ch of new Set(f.text.replace(/[\\s\\u00ad\\u2060]/g, ""))) {
        const telling = width('400 64px "Onest"', ch) !== width("400 64px monospace", ch);
        const a = width(w + ' 64px "' + f.family + '", "Onest"', ch), b = width(w + ' 64px "' + f.family + '", monospace', ch);
        if (!telling) unverified.push(ch);
        else if (a !== b) missing.push("U+" + ch.codePointAt(0).toString(16).toUpperCase().padStart(4, "0") + " " + ch);
      }
      out.push({ family: f.family, weight: w, missing, unverified: unverified.length });
    }
  }
  for (const el of document.querySelectorAll("[data-glyphs]")) {
    const r = out.find((o) => o.family === el.dataset.glyphs && String(o.weight) === el.dataset.weight);
    el.textContent = !r ? "" : r.missing.length
      ? "Glyph check: not in " + r.family + " " + r.weight + ", drawn by the fallback: " + r.missing.join(", ")
      : "Glyph check: every character of the display strings is in " + r.family + " " + r.weight;
  }
  window.__probe = out;
})();`;

function head(title, faces, fontCss, css) {
  const probe = JSON.stringify(faces).replace(/</g, "\\u003c");
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>${esc(title)}</title><style>${fontCss}\n${BASE_CSS}\n${css}</style>
<script type="application/json" id="probe">${probe}</script></head>`;
}

function faceVars(face) {
  return `--display:"${face.family}",${face.fallback};--w-display:${face.display};--w-wordmark:${face.wordmark}`;
}

function hero(c, lang) {
  return `<div lang="${lang}"><h1 class="display-1">${esc(c.headline)}</h1><p class="lead">${esc(c.lead)}</p>
<div class="ctas"><a class="btn btn-primary">${esc(c.test)}</a><a class="btn btn-secondary">${esc(c.order)}</a></div></div>`;
}

function swatches(pal) {
  const cell = (k) => pal[k] ? `<div><i style="background:${pal[k]}"></i><span><b>${k}</b>${pal[k]}</span></div>` : "";
  return `<div class="sw">${SWATCHES.map(cell).join("")}</div>`;
}

function contrastTable(pal) {
  const rows = PAIRS.filter(([fg, bg]) => pal[fg] && pal[bg]).map((p) => {
    const r = ratio(pal[p[0]], pal[p[1]]);
    return `<tr><td>${p[0]} on ${p[1]}</td><td>${p[3]}</td><td${r < p[2] ? ' class="fail"' : ""}>${r.toFixed(2)}:1</td></tr>`;
  });
  return `<table><tr><th>Pair</th><th>Use</th><th>Ratio</th></tr>${rows.join("")}</table>`;
}

function column(cls, name, pal, uz, ru, kb) {
  const paras = kb.text.split(/\n\s*\n/).map((p) => `<p>${esc(p)}</p>`).join("");
  const table = (theme) => `<div class="theme-${theme}">${contrastTable(pal[theme])}</div>`;
  return `<section class="pal ${cls}">
<p class="pal-name">${esc(name)}</p>
<div class="wm">${esc(uz.brand)}<span class="premium">Premium</span></div>
${hero(uz, "uz")}
${hero(ru, "ru")}
<div lang="uz"><h2 class="display-2">${esc(uz.section)}</h2><p class="intro">${esc(uz.intro)}</p></div>
<div lang="ru"><h2 class="display-2">${esc(ru.section)}</h2><p class="intro">${esc(ru.intro)}</p></div>
<div><article class="card" lang="ru"><h3>${esc(kb.title)}</h3>${paras}<a>${esc(ru.faqAll)}</a></article>
<p class="note" style="margin-top:8px">Card: the /megafertil block "${esc(KB_BLOCK)}" (KB ${kb.kb.join(", ") || "?"}), Russian as served.</p></div>
<div class="band" lang="uz"><h2 class="display-3">${esc(uz.faq)}</h2><a>${esc(uz.faqAll)}</a></div>
<div class="theme-light">${swatches(pal.light)}</div><div class="theme-dark">${swatches(pal.dark)}</div>
${table("light")}${table("dark")}
</section>`;
}

function facePage(face, fsRoot, ranges, today, uz, ru, kb) {
  const weights = [...new Set([face.display, face.wordmark])];
  const text = [uz.brand, uz.headline, ru.headline, uz.section, ru.section, uz.faq, UZ_APOSTROPHES].join(" ");
  const probe = [{ family: face.family, weights: [face.display], text }];
  const css = `${paletteCss("today", today)}\n${paletteCss("proposal", PROPOSAL)}\n.pal{${faceVars(face)}}`;
  const license = face.license ?? `OFL-1.1, @fontsource/${face.pkg} ${face.version}`;
  return `${head(`Specimen: ${face.family}`, probe, fontFaces(face, weights, fsRoot, ranges), css)}<body>
<div class="top"><h1>Display face: ${esc(face.family)} (${esc(face.role)}), text face: Onest</h1>
<p>Headlines ${face.display}, wordmark ${face.wordmark}; ${esc(license)}. Stack: ${esc(face.family)}, then ${esc(face.fallback)}.</p>
<p class="glyphs" data-glyphs="${esc(face.family)}" data-weight="${face.display}"></p>
<p>First column: today's palette (web/src/styles.css). Second column (below it on the phone): the R2 proposal (decision 10),
hex values to be fixed by the R4 contrast test.</p></div>
<div class="cols">${column("today", "Today: warm paper, gold hairlines", today, uz, ru, kb)}
${column("proposal", "R2 proposal: cool neutrals, indigo the only accent", PROPOSAL, uz, ru, kb)}</div>
<script>${PROBE}</script></body></html>`;
}

function comparePage(faces, fsRoot, ranges, uz, ru) {
  const fontCss = faces.map((f, i) => fontFaces(f, f.ladder, fsRoot, ranges, i === 0)).join("\n");
  const text = [uz.brand, uz.headline, ru.headline, uz.step, uz.faq, UZ_APOSTROPHES].join(" ");
  const probe = faces.map((f) => ({ family: f.family, weights: [f.display], text }));
  const rows = faces.map((f) => `<section class="row proposal" style='${faceVars(f)}'>
<p class="pal-name">${esc(f.family)}: ${esc(f.role)}</p>
<div class="ladder">${f.ladder.map((w) => `<span style="font-weight:${w}"><small>${w}</small>${esc(uz.brand)}</span>`).join("")}</div>
<h1 class="display-1" lang="uz">${esc(uz.headline)}</h1>
<h1 class="display-1" lang="ru">${esc(ru.headline)}</h1>
<h2 class="display-2" lang="uz">${esc(uz.step)}</h2>
<h2 class="display-2" lang="uz">${esc(uz.faq)}</h2>
<p class="note glyphs" data-glyphs="${esc(f.family)}" data-weight="${f.display}"></p></section>`);
  return `${head("Specimen: display faces", probe, fontCss, paletteCss("proposal", PROPOSAL))}<body>
<div class="top"><h1>Display faces side by side, R2 proposal palette</h1>
<p>Top row of each: the wordmark at every weight from 400 to 800 (the site ships Piazzolla at 500 only). Headlines at the weight used on the face page.</p></div>
<div class="cols" style="grid-template-columns:1fr">${rows.join("\n")}</div>
<script>${PROBE}</script></body></html>`;
}

// ---- render -------------------------------------------------------------------------------

async function main() {
  const arg = process.argv[2];
  if (!arg) {
    console.error("usage: node web/scripts/specimen.mjs <fonts-dir>  (a scratch npm install --prefix of the @fontsource packages)");
    process.exit(2);
  }
  const fsRoot = fontsourceRoot(resolve(arg));
  for (const f of FACES) if (f.pkg) f.version = JSON.parse(readFileSync(join(fsRoot, f.pkg, "package.json"), "utf8")).version;
  const ranges = siteRanges();
  const today = todayPalette();
  const [uz, ru, kb] = [copy("uz"), copy("ru"), await kbBlock()];
  mkdirSync(OUT, { recursive: true });

  const pages = FACES.map((f) => [f.id, facePage(f, fsRoot, ranges, today, uz, ru, kb)]);
  pages.push(["compare", comparePage(FACES, fsRoot, ranges, uz, ru)]);
  const probes = new Map();
  const browser = await chromium.launch();
  try {
    for (const [id, html] of pages) {
      const file = join(OUT, `${id}.html`);
      writeFileSync(file, html);
      for (const [width, height] of Object.entries(WIDTHS)) {
        for (const scheme of ["light", "dark"]) {
          const context = await browser.newContext({ viewport: { width: Number(width), height }, colorScheme: scheme });
          const page = await context.newPage();
          await page.goto(pathToFileURL(file).href);
          const result = await (await page.waitForFunction(() => window.__probe, null, { timeout: 30_000 })).jsonValue();
          for (const r of result) probes.set(`${r.family} ${r.weight}`, r);
          await page.screenshot({ path: join(OUT, `${id}-${width}-${scheme}.png`), fullPage: true });
          await context.close();
        }
      }
      console.log(`${id}: ${id}.html + 4 PNGs`);
    }
  } finally {
    await browser.close();
  }

  const glyphs = [...probes.values()].map((r) => `- ${r.family} ${r.weight}: ${r.missing.length ? `missing ${r.missing.join(", ")}` : "all display characters present"}${r.unverified ? ` (${r.unverified} not testable)` : ""}`);
  const report = `# Specimen check (${new Date().toISOString().slice(0, 10)})\n\n## Glyphs of the display strings\n\n${glyphs.join("\n")}\n\n## WCAG contrast\n\n${contrastMarkdown(today)}\n`;
  writeFileSync(join(OUT, "specimen-check.md"), report);
  console.log(`\n${report}\nwritten to ${OUT}`);
}

main().catch((e) => {
  console.error(e.message ?? e);
  process.exit(1);
});
