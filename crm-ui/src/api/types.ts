// Wire types of /api/ui (see docs/API.md, "CRM UI API").

export type Role = "admin" | "consultant";

export interface Permissions {
  kb_view: boolean;
  kb_draft_uz: boolean;
  kb_approve_uz: boolean;
  kb_approve: boolean;
  calls_view: boolean;
}

export interface Me {
  authenticated: boolean;
  username?: string;
  role?: Role;
  permissions?: Permissions;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export type UzStatus = "missing" | "draft" | "approved";
export type RiskTier = 1 | 2 | 3;

export interface KbSection {
  name: string;
  count: number;
}

export interface KbMeta {
  sections: KbSection[];
  counts: {
    total: number;
    needs_review: number;
    approved: number;
    uz_draft: number;
    uz_approved: number;
  };
  risk_tiers: number[];
  uz_status: UzStatus[];
}

export interface KbListItem {
  number: number;
  section: string;
  question_ru: string;
  risk_tier: RiskTier;
  needs_review: boolean;
  approved: boolean;
  uz_status: UzStatus;
  active: boolean;
}

export type ReviewAction = "save_uz_draft" | "approve_uz" | "approve_ru" | "clear_needs_review";

export interface ReviewEvent {
  action: ReviewAction;
  user: string | null;
  at: string;
}

export interface EntryCan {
  draft_uz: boolean;
  approve_uz: boolean;
  approve: boolean;
  clear_needs_review: boolean;
}

export interface KbEntry extends KbListItem {
  id: number;
  answer_ru: string;
  question_uz: string;
  answer_uz: string;
  review_note: string;
  approved_by: string | null;
  approved_at: string | null;
  uz_approved_by: string | null;
  uz_approved_at: string | null;
  events: ReviewEvent[];
  can: EntryCan;
}

export interface UzDraft {
  question_uz: string;
  answer_uz: string;
}

export interface KbFilters {
  section?: string;
  risk_tier?: string;
  needs_review?: string;
  approved?: string;
  uz_status?: string;
  active?: string;
  q?: string;
}

export const KB_FILTER_KEYS: (keyof KbFilters)[] = [
  "section",
  "risk_tier",
  "needs_review",
  "approved",
  "uz_status",
  "active",
  "q",
];

export type Speaker = "caller" | "agent";
export type Language = "uz" | "ru" | "";
export type Outcome =
  | "route_andrologist"
  | "route_reproductologist"
  | "recommend_product"
  | "route_doctor_and_product"
  | "escalate_human"
  | "escalate_qa"
  | "no_answer"
  | "voicemail"
  | "";

export const OUTCOMES: Outcome[] = [
  "route_andrologist",
  "route_reproductologist",
  "recommend_product",
  "route_doctor_and_product",
  "escalate_human",
  "escalate_qa",
  "no_answer",
  "voicemail",
];

export type StageKey =
  | "vad_end_ms"
  | "stt_final_ms"
  | "rules_retrieval_ms"
  | "llm_first_token_ms"
  | "tts_first_chunk_ms"
  | "interrupted_after_ms";

export const STAGE_KEYS: StageKey[] = [
  "vad_end_ms",
  "stt_final_ms",
  "rules_retrieval_ms",
  "llm_first_token_ms",
  "tts_first_chunk_ms",
  "interrupted_after_ms",
];

export interface CallListItem {
  id: number;
  started_at: string;
  ended_at: string | null;
  direction: "inbound" | "outbound";
  from_number: string;
  to_number: string;
  caller_number: string;
  language_detected: Language;
  outcome: Outcome;
  final_state: string;
  duration_s: number | null;
  has_recording: boolean;
  has_escalation: boolean;
  open_escalations: number;
  needs_review: boolean;
  turns_count: number;
  lead_name: string | null;
}

export interface Turn {
  idx: number;
  ts: string;
  offset_s: number;
  speaker: Speaker;
  text: string;
  lang: Language;
  intent: string;
  state: string;
  kb_entry_id: number | null;
  kb_number: number | null;
  retrieval_score: number | null;
  latency_ms: number | null;
  stages: Partial<Record<StageKey, number>>;
}

export interface Escalation {
  id: number;
  reason: string;
  callback_phone: string;
  notes: string;
  resolved: boolean;
  resolved_at: string | null;
  assigned_to: string | null;
  created_at: string;
}

export interface CallDetail extends CallListItem {
  intake_json: Record<string, unknown>;
  lead: { id: number; name: string; phone: string } | null;
  turns: Turn[];
  escalations: Escalation[];
}

export interface CallFilters {
  date_from?: string;
  date_to?: string;
  lang?: string;
  outcome?: string;
  has_escalation?: string;
  has_recording?: string;
  q?: string;
}

export const CALL_FILTER_KEYS: (keyof CallFilters)[] = [
  "date_from",
  "date_to",
  "lang",
  "outcome",
  "has_escalation",
  "has_recording",
  "q",
];
