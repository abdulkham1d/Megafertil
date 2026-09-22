// Production and dev server for the website: Hono + Vike. Serves the pre-rendered and
// SSR pages, proxies ONLY the public API to the CRM (the token API and the session UI
// API are never reachable through the public origin), and renders sitemap.xml.
import { Hono } from "hono";
import { proxy } from "hono/proxy";
import vike from "@vikejs/hono";
import { LOCALES, localizedPath } from "#src/lib/locale";

const CRM_INTERNAL_URL = (process.env.CRM_INTERNAL_URL ?? "http://localhost:8010").replace(/\/$/, "");
const SITE_URL = (process.env.PUBLIC_SITE_URL ?? "https://megafertil.uz").replace(/\/$/, "");
const STATIC_PATHS = ["/", "/megafertil", "/test", "/order", "/faq", "/articles"];

const app = new Hono();

// Security headers for every response (rule 12: nothing loads from third-party hosts).
app.use("*", async (c, next) => {
  await next();
  c.header("X-Frame-Options", "DENY");
  c.header("X-Content-Type-Options", "nosniff");
  c.header("Referrer-Policy", "strict-origin-when-cross-origin");
  c.header(
    "Content-Security-Policy",
    "default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; font-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
  );
  // The HTML carries the visitor's theme (cookie -> <html data-theme>), so a shared cache
  // must keep the two variants apart. Assets do not vary.
  if (c.res.headers.get("content-type")?.includes("text/html")) c.header("Vary", "Cookie");
});

app.all("/api/public/*", (c) => {
  const url = new URL(c.req.url);
  const headers: Record<string, string> = {};
  for (const [key, value] of Object.entries(c.req.header())) {
    if (["cookie", "authorization", "host"].includes(key.toLowerCase())) continue;
    headers[key] = value;
  }
  const previous = c.req.header("x-forwarded-for");
  const client = (c.env as { incoming?: { socket?: { remoteAddress?: string } } } | undefined)?.incoming?.socket?.remoteAddress ?? "";
  headers["x-forwarded-for"] = [previous, client].filter(Boolean).join(", ");
  headers["x-forwarded-proto"] = url.protocol.replace(":", "");
  headers["x-forwarded-host"] = url.host;
  headers["host"] = new URL(CRM_INTERNAL_URL).host;
  return proxy(`${CRM_INTERNAL_URL}${url.pathname}${url.search}`, { ...c.req, headers });
});

// Uploaded media (product photos, certificates, article covers) come from the CRM.
app.get("/media/*", (c) => {
  const url = new URL(c.req.url);
  return proxy(`${CRM_INTERNAL_URL}${url.pathname}`, { headers: { host: new URL(CRM_INTERNAL_URL).host } });
});

// The token API and the consultant UI API never exist on the public origin.
app.all("/api/*", (c) => c.text("Not found", 404));

app.get("/robots.txt", (c) => {
  const lines = ["User-agent: *", "Allow: /", "Disallow: /api/", `Sitemap: ${SITE_URL}/sitemap.xml`, ""];
  return c.text(lines.join("\n"), 200, { "Cache-Control": "public, max-age=3600" });
});

app.get("/sitemap.xml", async (c) => {
  const urls: { loc: string; lastmod?: string }[] = [];
  for (const path of STATIC_PATHS) {
    for (const locale of LOCALES) urls.push({ loc: `${SITE_URL}${localizedPath(path, locale)}` });
  }
  try {
    for (const locale of LOCALES) {
      const res = await fetch(`${CRM_INTERNAL_URL}/api/public/content/articles?lang=${locale}&page_size=200`);
      if (res.ok) {
        const page = (await res.json()) as { items: { slug: string; published_at: string }[] };
        for (const a of page.items) {
          urls.push({ loc: `${SITE_URL}${localizedPath(`/articles/${a.slug}`, locale)}`, lastmod: a.published_at });
        }
      }
    }
  } catch {
    // the static part of the sitemap is still valid without the CRM
  }
  const body =
    `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n` +
    urls
      .map((u) => `  <url><loc>${u.loc}</loc>${u.lastmod ? `<lastmod>${u.lastmod.slice(0, 10)}</lastmod>` : ""}</url>`)
      .join("\n") +
    `\n</urlset>\n`;
  return c.body(body, 200, { "Content-Type": "application/xml; charset=utf-8", "Cache-Control": "public, max-age=3600" });
});

vike(app);

export default app;
