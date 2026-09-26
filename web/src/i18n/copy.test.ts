// Display copy guard (plan step B6). Browsers ship no Uzbek hyphenation dictionary, so a
// long word in a display heading can only break where the copy carries a soft hyphen
// (U+00AD); `hyphens: manual` on the display classes (src/styles.css) honours it. Without
// one, «rejalashtirayotganlar» ran past a 390px screen and the hero clipped its end.
// Page-meta keys work the other way round: +title / +description put their text verbatim
// into <title>, <meta name="description"> and link previews, so they never carry one.
// Copy hygiene (plan step Q0): both locales carry the same keys (rule 11), no value is
// empty, Uzbek writes oʻ / gʻ with U+02BB, and own copy has no em / en dash; the legal
// keys of e2e/fixtures/frozen.json are the dash allowlist (their text is frozen).
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import frozen from "../../e2e/fixtures/frozen.json";
import ru from "./ru.json";
import uz from "./uz.json";

const SHY = "\u00ad";
const MAX_WORD = 18; // visible characters; a Piazzolla display word this long fills a 328px column
const WEB = join(dirname(fileURLToPath(import.meta.url)), "../.."); // a string: jsdom replaces the global URL
const LOCALES = { uz, ru } as const;

type Entry = { key: string; value: string };

function flatten(node: unknown, prefix = ""): Entry[] {
  if (typeof node === "string") return [{ key: prefix, value: node }];
  if (node && typeof node === "object") {
    return Object.entries(node).flatMap(([k, v]) => flatten(v, prefix ? `${prefix}.${k}` : k));
  }
  return [];
}

/** Hero copy and every title / headline key: the strings set in the display faces. */
function isDisplayKey(key: string): boolean {
  const parts = key.split(".");
  const last = parts.at(-1) ?? "";
  return parts.includes("hero") || /^(title|headline)$/.test(last) || /(Title|Headline)$/.test(last);
}

function sourceFiles(dir: string): string[] {
  return (readdirSync(join(WEB, dir), { recursive: true }) as string[])
    .filter((f) => /\.tsx?$/.test(f) && !/\.test\.tsx?$/.test(f))
    .map((f) => join(WEB, dir, f));
}

const PAGE_FILES = sourceFiles("pages");
const META_FILES = PAGE_FILES.filter((f) => /\+(title|description)\.ts$/.test(f));
const META_KEYS = META_FILES.flatMap((f) => [...readFileSync(f, "utf8").matchAll(/(?:titleFor|descriptionFor)\("([^"]+)"\)/g)].map((m) => m[1]));
const RENDER_SOURCE = [...PAGE_FILES.filter((f) => !META_FILES.includes(f)), ...sourceFiles("src")].map((f) => readFileSync(f, "utf8")).join("\n");
/** Keys that only feed <title> / <meta>; a meta key also rendered on the page (order.title) stays a display key. */
const META_ONLY = new Set(META_KEYS.filter((key) => !RENDER_SOURCE.includes(`"${key}"`)));

/** Words as a line breaker sees them: spaces, slashes, hyphens and dashes already allow a break. */
function words(value: string): string[] {
  return value.split(/[\s/\u2010-\u2015-]+/).filter(Boolean);
}

/** The letters a reader sees: no soft hyphens, no punctuation around the word. */
const visible = (word: string) => word.replace(/[^\p{L}\p{M}\p{N}\u02bb\u02bc]/gu, "");

describe("display copy", () => {
  it("finds the page-meta keys it exempts", () => {
    expect(META_KEYS).toEqual(expect.arrayContaining(["home.title", "home.description", "order.title"]));
    expect(META_ONLY.has("home.title")).toBe(true);
    expect(META_ONLY.has("order.title")).toBe(false); // also the order page h1
  });

  it.each(Object.keys(LOCALES) as (keyof typeof LOCALES)[])("%s: every long display word carries a soft hyphen", (lang) => {
    const offenders = flatten(LOCALES[lang])
      .filter(({ key }) => isDisplayKey(key) && !META_ONLY.has(key))
      .flatMap(({ key, value }) =>
        words(value)
          .filter((word) => word.split(SHY).some((piece) => visible(piece).length > MAX_WORD))
          .map((word) => `${key}: «${visible(word)}» (${visible(word).length} characters)`),
      );
    expect(offenders, `split these at a U+00AD a native editor approves`).toEqual([]);
  });

  it.each(Object.keys(LOCALES) as (keyof typeof LOCALES)[])("%s: page-meta keys carry no soft hyphen", (lang) => {
    const leaks = flatten(LOCALES[lang])
      .filter(({ key, value }) => META_KEYS.includes(key) && value.includes(SHY))
      .map(({ key }) => key);
    expect(leaks, "a meta key lands verbatim in <title> / <meta>; split the key if the page heading needs a break").toEqual([]);
  });

  it("the Uzbek home headline breaks at «rejalashtira-yotganlar» (point flagged for native review)", () => {
    expect(uz.home.hero.headline).toContain(`rejalashtira${SHY}yotganlar`);
    expect(uz.home.hero.headline.replaceAll(SHY, "")).toBe("Farzand rejalashtirayotganlar uchun kuniga uch kapsula");
    expect(ru.home.hero.headline).not.toContain(SHY);
  });
});

// ---- copy hygiene (plan step Q0) ------------------------------------------------------

/** Translator notes, never rendered. */
const NOTE_KEY = /(^|\.)_meta$/;
/** i18next plural forms differ per language (uz one/other, ru one/few/many). */
const PLURAL = /_(zero|one|two|few|many|other)$/;
const LEGAL = new Set(Object.keys(frozen.legal.ru));
const DASH = /[\u2013\u2014]/;

const copy = (lang: keyof typeof LOCALES) => flatten(LOCALES[lang]).filter(({ key }) => !NOTE_KEY.test(key));

describe("copy hygiene", () => {
  it("uz and ru carry the same keys", () => {
    const keys = (lang: keyof typeof LOCALES) => [...new Set(copy(lang).map(({ key }) => key.replace(PLURAL, "")))].sort();
    expect(keys("uz")).toEqual(keys("ru"));
  });

  it.each(Object.keys(LOCALES) as (keyof typeof LOCALES)[])("%s: no empty value", (lang) => {
    expect(copy(lang).filter(({ value }) => value.trim() === "").map(({ key }) => key)).toEqual([]);
  });

  it("uz writes oʻ / gʻ with U+02BB, never an ASCII apostrophe or a quote mark", () => {
    const offenders = copy("uz")
      .filter(({ value }) => /['`]|[oOgG][\u2018\u2019]/.test(value))
      .map(({ key, value }) => `${key}: ${value.slice(0, 60)}`);
    expect(offenders).toEqual([]);
  });

  it("finds a dash where one is written (guard for the check below)", () => {
    expect(copy("ru").some(({ value }) => DASH.test(value))).toBe(true);
  });

  // Known failure: R6 rewrites own copy without dashes (plans/megafertil-finish.md). This
  // turns red once the copy is clean; R6 then makes it a plain `it`.
  it.fails("fixme R6: no U+2014 / U+2013 in own copy outside the legal keys", () => {
    const offenders = (Object.keys(LOCALES) as (keyof typeof LOCALES)[]).flatMap((lang) =>
      copy(lang)
        .filter(({ key, value }) => !LEGAL.has(key) && DASH.test(value))
        .map(({ key }) => `${lang} ${key}`),
    );
    expect(offenders).toEqual([]);
  });
});
