// State machine of the free test: one question per screen, answers kept locally and
// autosaved, resume from storage. Pure functions — the component only dispatches.
import type { TestQuestion } from "#src/lib/api";

export type Stage = "intro" | "question" | "finishing" | "result" | "contact" | "thanks" | "declined";

export interface WizardState {
  stage: Stage;
  index: number;
  answers: Record<string, string>;
  sessionId: string | null;
  error: string | null;
}

export type WizardAction =
  | { type: "start"; sessionId: string; answers?: Record<string, string> }
  | { type: "answer"; key: string; value: string }
  | { type: "next"; total: number; from: number }
  | { type: "goto"; index: number }
  | { type: "back" }
  | { type: "finish" }
  | { type: "finished" }
  | { type: "wants_contact"; yes: boolean }
  | { type: "thanks" }
  | { type: "error"; message: string | null };

export const initialState: WizardState = {
  stage: "intro",
  index: 0,
  answers: {},
  sessionId: null,
  error: null,
};

/** The first unanswered question, so a resumed session continues where it stopped. */
export function firstUnanswered(questions: TestQuestion[], answers: Record<string, string>): number {
  const i = questions.findIndex((q) => !(q.key in answers));
  return i === -1 ? Math.max(0, questions.length - 1) : i;
}

export function reduce(state: WizardState, action: WizardAction): WizardState {
  switch (action.type) {
    case "start":
      return { ...state, stage: "question", sessionId: action.sessionId, answers: action.answers ?? {}, index: 0, error: null };
    case "answer":
      return { ...state, answers: { ...state.answers, [action.key]: action.value }, error: null };
    case "next":
      // `from` makes the action idempotent: a double tap that dispatches twice from the
      // same screen advances once, never skipping a question.
      if (action.from !== state.index) return state;
      if (state.index + 1 >= action.total) return { ...state, stage: "finishing", error: null };
      return { ...state, index: state.index + 1, error: null };
    case "goto":
      return { ...state, stage: "question", index: Math.max(0, action.index), error: null };
    case "back":
      return { ...state, index: Math.max(0, state.index - 1), error: null };
    case "finish":
      return { ...state, stage: "finishing", error: null };
    case "finished":
      return { ...state, stage: "result", error: null };
    case "wants_contact":
      return { ...state, stage: action.yes ? "contact" : "declined", error: null };
    case "thanks":
      return { ...state, stage: "thanks", error: null };
    case "error":
      return { ...state, error: action.message, stage: state.stage === "finishing" ? "question" : state.stage };
  }
}

export function isAnswered(state: WizardState, question: TestQuestion | undefined): boolean {
  return question !== undefined && question.key in state.answers;
}

export function allAnswered(questions: TestQuestion[], answers: Record<string, string>): boolean {
  return questions.every((q) => q.key in answers);
}

// ---- persistence (per browser) --------------------------------------------------------

const STORAGE_KEY = "mf.test";

export interface StoredSession {
  sessionId: string;
  lang: string;
  answers: Record<string, string>;
  finished: boolean;
}

export function loadStored(storage: Storage | undefined): StoredSession | null {
  try {
    const raw = storage?.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as StoredSession;
    return typeof parsed.sessionId === "string" ? parsed : null;
  } catch {
    return null;
  }
}

export function saveStored(storage: Storage | undefined, session: StoredSession): void {
  try {
    storage?.setItem(STORAGE_KEY, JSON.stringify(session));
  } catch {
    // storage blocked: the server still has the answers
  }
}

export function clearStored(storage: Storage | undefined): void {
  try {
    storage?.removeItem(STORAGE_KEY);
  } catch {
    // ignore
  }
}
