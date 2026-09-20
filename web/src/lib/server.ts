// Server-side data loading for +data hooks: the Hono server talks to the CRM directly
// (CRM_INTERNAL_URL), with a short timeout, one retry, and a 30 s in-memory cache so
// admin edits show up without a rebuild while a burst of requests does not hammer
// the CRM. Never used in the browser.
const CRM_INTERNAL_URL = (process.env.CRM_INTERNAL_URL ?? "http://localhost:8010").replace(/\/$/, "");
const TIMEOUT_MS = 3000;
const CACHE_MS = 30_000;

interface Entry {
  at: number;
  value: unknown;
}

const cache = new Map<string, Entry>();

async function once<T>(url: string): Promise<T> {
  const response = await fetch(url, { headers: { Accept: "application/json" }, signal: AbortSignal.timeout(TIMEOUT_MS) });
  if (!response.ok) throw new Error(`${response.status} for ${url}`);
  return (await response.json()) as T;
}

/** Fetch `/api/public/<path>` from the CRM, cached for 30 s per path. */
export async function serverFetch<T>(path: string, { cacheMs = CACHE_MS }: { cacheMs?: number } = {}): Promise<T> {
  const url = `${CRM_INTERNAL_URL}/api/public${path}`;
  const hit = cache.get(url);
  if (hit && Date.now() - hit.at < cacheMs) return hit.value as T;
  let value: T;
  try {
    value = await once<T>(url);
  } catch {
    value = await once<T>(url);
  }
  cache.set(url, { at: Date.now(), value });
  return value;
}

/** Like serverFetch, but a failure yields `fallback` instead of a 500 page. */
export async function serverFetchOr<T>(path: string, fallback: T, options?: { cacheMs?: number }): Promise<T> {
  try {
    return await serverFetch<T>(path, options);
  } catch {
    return fallback;
  }
}

export function clearServerCache(): void {
  cache.clear();
}
