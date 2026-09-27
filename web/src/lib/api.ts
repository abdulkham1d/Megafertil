// Client for the CRM's public API (/api/public, no auth — see docs/API.md "Public API").
// In the browser the path is relative (same origin through the Vite proxy or the Hono
// server); during SSR the Hono server talks to the CRM directly on CRM_INTERNAL_URL.
import type { Locale } from "./locale";

export const PUBLIC_API = "/api/public";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  constructor(status: number, detail: string) {
    super(`${status}: ${detail}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

function baseUrl(): string {
  if (typeof window !== "undefined") return PUBLIC_API;
  const internal = process.env.CRM_INTERNAL_URL ?? "http://localhost:8010";
  return `${internal.replace(/\/$/, "")}${PUBLIC_API}`;
}

async function readDetail(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (body.detail !== undefined) return JSON.stringify(body.detail);
  } catch {
    // not JSON
  }
  return response.statusText || `HTTP ${response.status}`;
}

export async function api<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(`${baseUrl()}${path}`, {
    method,
    headers,
    body: body === undefined ? null : JSON.stringify(body),
    ...(signal ? { signal } : {}),
  });
  if (!response.ok) throw new ApiError(response.status, await readDetail(response));
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  const s = search.toString();
  return s ? `?${s}` : "";
}

// ---- wire types (mirror crm/website/public_content.py and public_forms.py) ------------------------------------

export interface Attribution {
  session_id: string;
  utm_source?: string;
  utm_medium?: string;
  utm_campaign?: string;
  utm_content?: string;
  utm_term?: string;
  referrer?: string;
  landing_path?: string;
}

export interface SiteSettings {
  brand_name: string;
  phone: string;
  telegram: string;
  delivery_text: string;
  order_note: string;
  currency: string;
}

export interface ProductVariant {
  id: number;
  sku: string;
  title: string;
  capsules: number;
  price: number | null;
  old_price: number | null;
}

export interface ProductMedia {
  kind: "image" | "video" | "certificate";
  url: string;
  title: string;
}

export type SectionKey = "what" | "who" | "goal" | "composition" | "components" | "usage";

export interface ProductSection {
  key: SectionKey;
  text: string;
}

export type BlockKind = "mechanism" | "component" | "comparison" | "audience" | "course" | "safety";

/** Product storytelling block: verbatim KB text the client approved, with its Q numbers. */
export interface ProductBlock {
  kind: BlockKind;
  slug: string;
  title: string;
  text: string;
  source_kb: number[];
}

export interface Product {
  name: string;
  sections: ProductSection[];
  blocks: ProductBlock[];
  variants: ProductVariant[];
  media: ProductMedia[];
}

export interface FaqItem {
  id: number;
  question: string;
  answer: string;
}

export interface Review {
  id: number;
  name: string;
  city: string;
  text: string;
  rating: number;
  date: string;
}

export interface ArticleSummary {
  slug: string;
  title: string;
  lead: string;
  category: string;
  cover: string;
  published_at: string;
}

export interface Article extends ArticleSummary {
  body_html: string;
  author: string;
  meta_description: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface TestOption {
  key: string;
  label: string;
}

/** A `show_if` entry: holds when the earlier question `question` is asked and was answered
 * with one of the option keys in `in`. */
export interface TestCondition {
  question: string;
  in: string[];
}

export interface TestQuestion {
  key: string;
  text: string;
  help: string;
  options: TestOption[];
  /** Asked only when every condition holds; empty = always asked. The server decides the
   * result from the visible answers only (docs/API.md, "The free test"). */
  show_if: TestCondition[];
  /** The question worded for the audience, by the `planning` answer; a missing key means
   * `text`. Empty until the client approves the wording (definition v2 has none). */
  text_by_planning: Record<string, string>;
}

export interface TestDefinition {
  version: number;
  draft: boolean;
  available: boolean;
  name: string;
  questions: TestQuestion[];
}

export interface TestSession {
  id: string;
  finished: boolean;
  answered: string[];
  result_key: string | null;
}

export interface TestResult {
  result_key: string;
  cta: "consult" | "specialist" | "product";
  title: string;
  paragraphs: string[];
  no_guarantee: string;
  kb: number[];
}

export interface OrderIn extends Attribution {
  variant_id: number;
  quantity: number;
  name: string;
  phone: string;
  region: string;
  district: string;
  address: string;
  delivery_method: "courier" | "pickup" | "post";
  comment: string;
  lang: Locale;
  website?: string; // honeypot, must stay empty
}

export interface OrderOut {
  id: string;
  amount: number | null;
  currency: string;
}

export type FunnelEventName =
  | "page_view"
  | "viewed_product"
  | "test_started"
  | "test_abandoned"
  | "test_finished"
  | "checkout_started"
  | "checkout_abandoned"
  | "order_placed"
  | "callback_requested";

export interface FunnelEventIn {
  event: FunnelEventName;
  path: string;
  lang: Locale;
  ts?: string;
}

// ---- endpoints ---------------------------------------------------------------------

export const fetchSettings = () => api<SiteSettings>("GET", "/content/settings");
export const fetchProduct = (lang: Locale) => api<Product>("GET", `/content/product${query({ lang })}`);
export const fetchFaq = (lang: Locale) => api<FaqItem[]>("GET", `/content/faq${query({ lang })}`);
export const fetchReviews = (lang: Locale) => api<Review[]>("GET", `/content/reviews${query({ lang })}`);
export const fetchArticles = (lang: Locale, category?: string, page = 1) =>
  api<Page<ArticleSummary>>("GET", `/content/articles${query({ lang, category, page })}`);
export const fetchArticle = (lang: Locale, slug: string) =>
  api<Article>("GET", `/content/articles/${encodeURIComponent(slug)}${query({ lang })}`);

export const fetchTestDefinition = (lang: Locale) =>
  api<TestDefinition>("GET", `/test/definition${query({ lang })}`);
export const startTestSession = (lang: Locale, attribution: Attribution) =>
  api<TestSession>("POST", "/test/sessions", { lang, ...attribution });
export const saveTestAnswers = (id: string, answers: Record<string, string>) =>
  api<TestSession>("PUT", `/test/sessions/${id}/answers`, { answers });
export const finishTestSession = (id: string, lang: Locale) =>
  api<TestResult>("POST", `/test/sessions/${id}/finish`, { lang });
export const sendTestContact = (
  id: string,
  payload: { name: string; phone: string; wants_contact: boolean; website?: string },
) => api<{ ok: boolean }>("POST", `/test/sessions/${id}/contact`, payload);

export const placeOrder = (payload: OrderIn) => api<OrderOut>("POST", "/orders", payload);
export const sendEvents = (attribution: Attribution, events: FunnelEventIn[]) =>
  api<void>("POST", "/events", { ...attribution, events });
export const requestCallback = (payload: Attribution & { name: string; phone: string; lang: Locale; website?: string }) =>
  api<{ ok: boolean }>("POST", "/leads", payload);
