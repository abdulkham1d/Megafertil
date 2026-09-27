// Performance guard against the Q0 baseline (web/e2e-shots/baseline.json, plan step Q0).
// Exits 1 when a Lighthouse category score of a page falls below its baseline score, or
// when the critical JS of a baseline path grows more than 5 % (gzip bytes) over its
// baseline. Critical JS is measured as Q0 did: every <script src> and
// <link rel=modulepreload> .js in the server HTML, fetched, summed, gzip level 9.
//   node web/scripts/baseline.mjs                  runs web/scripts/lighthouse.mjs (label "compare") first
//   node web/scripts/baseline.mjs --run <label>    reads web/e2e-shots/lighthouse/<label>/ instead
//   node web/scripts/baseline.mjs --record [--run <label>]
//                                                  rewrites baseline.json from the run (a deliberate re-baseline)
// The site measured is E2E_BASE_URL (default http://127.0.0.1:8081), as for lighthouse.mjs.
// A page that is not a 200 HTML page with scripts, or a script that does not load, fails the
// run (exit 1) instead of reading as a smaller bundle; so does a bundle that halved.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

const WEB = join(dirname(fileURLToPath(import.meta.url)), "..");
const BASELINE = join(WEB, "e2e-shots", "baseline.json");
const BASE = (process.env.E2E_BASE_URL ?? "http://127.0.0.1:8081").replace(/\/$/, "");
const JS_GROWTH_LIMIT = 0.05;
const JS_DROP_LIMIT = -0.5; // a halved bundle is more likely a broken page than a win: re-record on purpose
const PAGES = ["home", "megafertil"]; // the reports lighthouse.mjs writes

const args = process.argv.slice(2);
const record = args.includes("--record");
const runIndex = args.indexOf("--run");
const label = runIndex >= 0 ? args[runIndex + 1] : "compare";
if (!label || args.some((a, i) => a.startsWith("--") && !["--record", "--run"].includes(a)) || (runIndex >= 0 && label.startsWith("--"))) {
  console.error("usage: node web/scripts/baseline.mjs [--run <label>] [--record]");
  process.exit(2);
}

if (runIndex < 0) {
  execFileSync(process.execPath, [join(WEB, "scripts", "lighthouse.mjs"), label], { stdio: "inherit", env: process.env });
}

/** The numbers Q0 recorded from one Lighthouse JSON report. */
function lighthouseSummary(name) {
  const file = join(WEB, "e2e-shots", "lighthouse", label, `${name}.json`);
  if (!existsSync(file)) throw new Error(`no Lighthouse report ${file}`);
  const report = JSON.parse(readFileSync(file, "utf8"));
  const audits = report.audits;
  return {
    url: new URL(report.finalDisplayedUrl).pathname,
    lighthouseVersion: report.lighthouseVersion,
    scores: Object.fromEntries(Object.entries(report.categories).map(([k, v]) => [k, Math.round(v.score * 100)])),
    lcpMs: Math.round(audits["largest-contentful-paint"].numericValue),
    cls: audits["cumulative-layout-shift"].numericValue,
    tbtMs: Math.round(audits["total-blocking-time"].numericValue),
  };
}

/** A 404 or 500 page carries no scripts, which would read as a smaller bundle: fail instead. */
async function fetchOk(url, what) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${what} ${url}: HTTP ${res.status}`);
  return res;
}

async function criticalJs(path) {
  const res = await fetchOk(BASE + path, "page");
  if (!(res.headers.get("content-type") ?? "").includes("text/html")) throw new Error(`page ${BASE + path}: not text/html`);
  const html = await res.text();
  const srcs = new Set([
    ...[...html.matchAll(/<script[^>]*\bsrc="([^"]+)"/g)].map((m) => m[1]),
    ...[...html.matchAll(/<link[^>]*rel="modulepreload"[^>]*href="([^"]+)"/g)].map((m) => m[1]),
    ...[...html.matchAll(/<link[^>]*href="([^"]+)"[^>]*rel="modulepreload"/g)].map((m) => m[1]),
  ]);
  const files = [...srcs].filter((s) => s.endsWith(".js"));
  if (files.length === 0) throw new Error(`page ${BASE + path}: no scripts in the server HTML`);
  const bodies = await Promise.all(files.map(async (src) => Buffer.from(await (await fetchOk(new URL(src, BASE), "script")).arrayBuffer())));
  return {
    files: files.length,
    rawBytes: bodies.reduce((sum, b) => sum + b.length, 0),
    gzBytes: bodies.reduce((sum, b) => sum + gzipSync(b, { level: 9 }).length, 0),
  };
}

const measuredLighthouse = Object.fromEntries(PAGES.map((name) => [name, lighthouseSummary(name)]));
const baseline = existsSync(BASELINE) ? JSON.parse(readFileSync(BASELINE, "utf8")) : null;
const jsPaths = baseline ? Object.keys(baseline.criticalJs) : ["/", "/ru", "/megafertil", "/ru/megafertil"];
let measuredJs;
try {
  measuredJs = Object.fromEntries(await Promise.all(jsPaths.map(async (path) => [path, await criticalJs(path)])));
} catch (error) {
  console.error(`MEASUREMENT FAILED (nothing recorded or compared): ${error.message}`);
  process.exit(1);
}

if (record) {
  let commit = "unknown";
  try {
    commit = execFileSync("git", ["rev-parse", "--short", "HEAD"], { cwd: WEB, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
  } catch {
    // outside a git checkout the commit stays unknown
  }
  const out = {
    _comment: `Performance baseline (plan step Q0; binding review fix of R7/R9/R10/C4), re-recorded by web/scripts/baseline.mjs --record from Lighthouse run "${label}" on ${BASE}. Critical JS: every <script src> and <link rel=modulepreload> .js in the server HTML, summed, gzip level 9.`,
    recordedAt: new Date().toISOString().slice(0, 10),
    commit,
    lighthouse: measuredLighthouse,
    criticalJs: measuredJs,
  };
  writeFileSync(BASELINE, JSON.stringify(out, null, 2) + "\n");
  console.log(`recorded ${BASELINE}`);
  process.exit(0);
}

if (!baseline) {
  console.error(`no baseline at ${BASELINE}: record one with --record`);
  process.exit(2);
}

const failures = [];
console.log(`baseline ${baseline.recordedAt} (${baseline.commit}) vs run "${label}" on ${BASE}`);
for (const name of PAGES) {
  const was = baseline.lighthouse[name];
  const now = measuredLighthouse[name];
  if (now.url !== was.url) failures.push(`${name}: the report is for ${now.url}, the baseline for ${was.url}`);
  const cells = Object.entries(was.scores).map(([category, score]) => {
    const got = now.scores[category];
    if (got === undefined || got < score) failures.push(`${name} ${category} ${got ?? "missing"} < ${score}`);
    return `${category} ${got ?? "-"}/${score}`;
  });
  console.log(`  lighthouse ${name} (${now.url}): ${cells.join(", ")}; LCP ${now.lcpMs} ms (was ${was.lcpMs}), CLS ${now.cls} (was ${was.cls}), TBT ${now.tbtMs} ms (was ${was.tbtMs})`);
}
for (const [path, was] of Object.entries(baseline.criticalJs)) {
  const now = measuredJs[path];
  const growth = now.gzBytes / was.gzBytes - 1;
  if (growth > JS_GROWTH_LIMIT) failures.push(`critical JS ${path} ${now.gzBytes} B gz is ${(growth * 100).toFixed(1)} % over ${was.gzBytes} B`);
  if (growth < JS_DROP_LIMIT) failures.push(`critical JS ${path} ${now.gzBytes} B gz is ${(-growth * 100).toFixed(1)} % under ${was.gzBytes} B: a broken page? re-record with --record if it is real`);
  console.log(`  critical JS ${path}: ${now.files} files, ${now.gzBytes} B gz (was ${was.gzBytes}, ${growth >= 0 ? "+" : ""}${(growth * 100).toFixed(2)} %), ${now.rawBytes} B raw (was ${was.rawBytes})`);
}
if (failures.length) {
  console.error(`REGRESSION:\n  ${failures.join("\n  ")}`);
  process.exit(1);
}
console.log("OK: no score below the baseline, critical JS within +5 %");
