// Preservation contract (plan step Q0): what a redesign must keep, read from the source
// and compared with e2e/fixtures/frozen.json. Routes, nav labels, legal copy, funnel event
// names, form field names and their order, data-testids and the wordmark change only with
// an owner-approved docs/DECISIONS.md line and the same edit to frozen.json. The live
// pages (anchor ids) are checked by e2e/layout.spec.ts.
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import frozen from "../../e2e/fixtures/frozen.json";
import ru from "../i18n/ru.json";
import uz from "../i18n/uz.json";

const WEB = join(dirname(fileURLToPath(import.meta.url)), "../.."); // a string: jsdom replaces the global URL
const LOCALES = { uz, ru } as const;
type Lang = keyof typeof LOCALES;

const read = (path: string) => readFileSync(join(WEB, path), "utf8");

function sourceFiles(dir: string): string[] {
  return (readdirSync(join(WEB, dir), { recursive: true }) as string[])
    .filter((f) => /\.tsx?$/.test(f) && !/\.test\.tsx?$/.test(f))
    .map((f) => join(dir, f));
}

/** "nav.product" -> the string at that path, or undefined. */
function lookup(tree: unknown, key: string): unknown {
  return key.split(".").reduce<unknown>((node, part) => (node && typeof node === "object" ? (node as Record<string, unknown>)[part] : undefined), tree);
}

/** Vike filesystem routes: every directory under pages/ with a +Page.tsx, except _error. */
function routes(): string[] {
  return (readdirSync(join(WEB, "pages"), { recursive: true }) as string[])
    .filter((f) => f.endsWith(`${sep}+Page.tsx`) || f === "+Page.tsx")
    .map((f) => f.split(sep).slice(0, -1))
    .filter((parts) => parts[0] !== "_error")
    .map((parts) => (parts.length === 1 && parts[0] === "index" ? "/" : `/${parts.join("/")}`))
    .sort();
}

/** name="…" attributes of a form component, in source order. */
const fieldNames = (source: string) => [...source.matchAll(/\bname="([^"]+)"/g)].map((m) => m[1]);

describe("frozen contract", () => {
  it("routes are the frozen ones", () => {
    expect(routes()).toEqual([...frozen.routes].sort());
  });

  it("the header nav keeps its items, order and targets", () => {
    const header = read("src/components/Header.tsx");
    const items = [...header.matchAll(/\{\s*key:\s*"([a-z]+)",\s*href:\s*"([^"]+)"\s*\}/g)].map((m) => ({ key: m[1], href: m[2] }));
    expect(items).toEqual(frozen.nav.items);
  });

  it.each(Object.keys(LOCALES) as Lang[])("%s: nav labels are the frozen ones", (lang) => {
    const labels = frozen.nav.labels[lang];
    const actual = Object.fromEntries(Object.keys(labels).map((key) => [key, lookup(LOCALES[lang], `nav.${key}`)]));
    expect(actual).toEqual(labels);
  });

  it.each(Object.keys(LOCALES) as Lang[])("%s: legal copy is unchanged", (lang) => {
    const legal = frozen.legal[lang];
    const actual = Object.fromEntries(Object.keys(legal).map((key) => [key, lookup(LOCALES[lang], key)]));
    expect(actual).toEqual(legal);
  });

  it("every legal key is still rendered, and the result still shows the Q9 line from the API", () => {
    const source = [...sourceFiles("src"), ...sourceFiles("pages")].map(read).join("\n");
    for (const key of Object.keys(frozen.legal.ru)) expect(source, key).toContain(`t("${key}")`);
    const result = read("src/features/test/ResultView.tsx");
    for (const field of frozen.apiLegal) expect(result).toMatch(new RegExp(`\\{result\\.${field}\\}`));
  });

  it("funnel event names in api.ts are the frozen ones", () => {
    const api = read("src/lib/api.ts");
    const union = /export type FunnelEventName =([^;]+);/.exec(api)?.[1] ?? "";
    const names = [...union.matchAll(/"([a-z_]+)"/g)].map((m) => m[1]);
    expect(names).toEqual(frozen.funnelEvents);
  });

  it("form field names and their order are unchanged", () => {
    expect(fieldNames(read("src/features/order/OrderForm.tsx"))).toEqual(frozen.formFields.order);
    expect(fieldNames(read("src/features/test/ContactForm.tsx"))).toEqual(frozen.formFields.contact);
    // the callback request is the contact form, so it inherits those names
    expect(read("src/features/callback/CallbackBlock.tsx")).toMatch(/<ContactForm\b/);
  });

  it("every frozen data-testid is still in the source", () => {
    const source = [...sourceFiles("src"), ...sourceFiles("pages")].map(read).join("\n");
    const ids = new Set([...source.matchAll(/(?:data-testid|testId)=(?:"([^"]+)"|\{`([^`$]+)\$\{)/g)].map((m) => m[1] ?? `${m[2]}*`));
    expect(frozen.testids.filter((id) => !ids.has(id))).toEqual([]);
  });

  it("the wordmark reads MegaFertil + Premium", () => {
    for (const lang of Object.keys(LOCALES) as Lang[]) expect(LOCALES[lang].brand.site).toBe(frozen.wordmark.text);
    const header = read("src/components/Header.tsx");
    expect(header).toContain('{t("brand.site")}');
    expect(header).toMatch(new RegExp(`>\\s*${frozen.wordmark.suffix}\\s*<`));
  });

  it("the frozen anchor list covers every fixed route", () => {
    const fixed = frozen.routes.filter((route) => !route.includes("@"));
    expect(Object.keys(frozen.anchors).sort()).toEqual([...fixed].sort());
  });
});
