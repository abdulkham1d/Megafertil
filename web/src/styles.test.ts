// jsdom renders no CSS (vitest css: false), so this pins the source of the one rule the
// phone QA measured: a standalone `.link` is a 40px tap target that looks and sits like
// text. The halo (padding) and its give-back (negative margin) must stay equal, and the
// `lh` pair must stay inside @supports: as a plain second declaration the CSS minifier
// kept only it and dropped the fallback. Measured on a build: 40px at 360, 390 and 844.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// a string path: jsdom replaces the global URL
const css = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "styles.css"), "utf8");

/** Every `{ ... }` body of rules whose selector is exactly `.link` (no nesting inside). */
const linkRules = [...css.matchAll(/(?:^|[\s}])\.link\s*\{([^}]*)\}/g)].map((m) => m[1] ?? "");

describe("styles.css .link", () => {
  it("has a 40px tap halo with a fallback that the page does not feel", () => {
    expect(linkRules).toHaveLength(2);
    const [base, modern] = linkRules;
    expect(base).toMatch(/@apply inline-block\b/);
    expect(base).toMatch(/padding-block:\s*8px;/);
    expect(base).toMatch(/margin-block:\s*-8px;/);
    expect(modern).toMatch(/padding-block:\s*max\(0px,\s*\(40px - 1lh\) \/ 2\);/);
    expect(modern).toMatch(/margin-block:\s*min\(0px,\s*\(1lh - 40px\) \/ 2\);/);
    expect(css).toMatch(/@supports \(height: 1lh\) \{\s*\.link \{/);
  });

  it("keeps display words breaking only at soft hyphens (B6)", () => {
    expect(css).toMatch(/\.display-1,\s*\.display-2,\s*\.display-3\s*\{\s*hyphens: manual;/);
  });
});
