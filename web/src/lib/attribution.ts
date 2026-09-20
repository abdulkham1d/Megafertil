// Session id + traffic attribution (TZ §9, §12): captured once per browser session from
// the landing URL, kept in storage, attached to every submission and funnel event.
// No third-party analytics: everything goes to our own CRM (CLAUDE.md rule 12).
import type { Attribution, FunnelEventIn, FunnelEventName } from "./api";
import { sendEvents } from "./api";
import { extractLocale, type Locale } from "./locale";

const SESSION_KEY = "mf.session";
const ATTRIBUTION_KEY = "mf.attribution";
const UTM_KEYS = ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"] as const;

function safeGet(storage: Storage | undefined, key: string): string | null {
  try {
    return storage?.getItem(key) ?? null;
  } catch {
    return null;
  }
}

function safeSet(storage: Storage | undefined, key: string, value: string): void {
  try {
    storage?.setItem(key, value);
  } catch {
    // private mode / blocked storage: attribution is best effort
  }
}

function randomId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export function sessionId(): string {
  if (typeof window === "undefined") return "";
  const existing = safeGet(window.localStorage, SESSION_KEY);
  if (existing) return existing;
  const fresh = randomId();
  safeSet(window.localStorage, SESSION_KEY, fresh);
  return fresh;
}

/** Reads utm/referrer from the current URL the first time, then reuses the stored copy. */
export function captureAttribution(location: Location = window.location, referrer = document.referrer): Attribution {
  const stored = safeGet(window.sessionStorage, ATTRIBUTION_KEY);
  if (stored) {
    try {
      const parsed = JSON.parse(stored) as Attribution;
      return { ...parsed, session_id: sessionId() };
    } catch {
      // fall through and recapture
    }
  }
  const params = new URLSearchParams(location.search);
  const attribution: Attribution = { session_id: sessionId(), landing_path: location.pathname };
  for (const key of UTM_KEYS) {
    const value = params.get(key);
    if (value) attribution[key] = value.slice(0, 200);
  }
  const ref = params.get("ref");
  if (ref) attribution.utm_source ??= ref.slice(0, 200);
  if (referrer) attribution.referrer = referrer.slice(0, 500);
  safeSet(window.sessionStorage, ATTRIBUTION_KEY, JSON.stringify(attribution));
  return attribution;
}

let queue: FunnelEventIn[] = [];
let flushTimer: ReturnType<typeof setTimeout> | null = null;

async function flush(): Promise<void> {
  if (queue.length === 0) return;
  const batch = queue.slice(0, 20);
  queue = queue.slice(20);
  try {
    await sendEvents(captureAttribution(), batch);
  } catch {
    // events are best effort; never block the user
  }
  if (queue.length) void flush();
}

/** The page path without the language prefix, so "/ru/test" and "/test" aggregate together. */
function currentPath(): string {
  return extractLocale(window.location.pathname).pathname;
}

/** Queue a funnel event; batched and sent shortly after (max 20 per request). */
export function track(event: FunnelEventName, lang: Locale, path?: string): void {
  if (typeof window === "undefined") return;
  queue.push({ event, path: path ?? currentPath(), lang, ts: new Date().toISOString() });
  if (flushTimer) clearTimeout(flushTimer);
  flushTimer = setTimeout(() => void flush(), 800);
}

function beacon(events: FunnelEventIn[]): void {
  if (events.length === 0 || typeof navigator.sendBeacon !== "function") return;
  const body = JSON.stringify({ ...captureAttribution(), events: events.slice(-20) });
  navigator.sendBeacon("/api/public/events", new Blob([body], { type: "application/json" }));
}

/** For page unload: one synchronous beacon with whatever is queued plus the event. */
export function trackBeacon(event: FunnelEventName, lang: Locale): void {
  if (typeof window === "undefined") return;
  const events = [...queue, { event, path: currentPath(), lang, ts: new Date().toISOString() }];
  queue = [];
  beacon(events);
}

/** Whatever is still batched when the page goes away is sent as a beacon, not lost. */
export function flushOnPageHide(): () => void {
  if (typeof window === "undefined") return () => undefined;
  function onHide() {
    if (flushTimer) clearTimeout(flushTimer);
    flushTimer = null;
    const events = queue;
    queue = [];
    beacon(events);
  }
  window.addEventListener("pagehide", onHide);
  return () => window.removeEventListener("pagehide", onHide);
}
