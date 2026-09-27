import { describe, expect, it } from "vitest";
import type { TestQuestion } from "#src/lib/api";
import { allAnswered, clearStored, firstUnanswered, initialState, isAnswered, loadStored, reduce, saveStored } from "./wizard";

const questions: TestQuestion[] = [
  { key: "planning", text: "Who", help: "", options: [{ key: "both", label: "Both" }, { key: "female", label: "F" }], show_if: [], text_by_planning: {} },
  { key: "age_female", text: "Age", help: "", options: [{ key: "a30_34", label: "30-34" }, { key: "na", label: "n/a" }], show_if: [], text_by_planning: {} },
  { key: "stress", text: "Stress", help: "", options: [{ key: "low", label: "low" }, { key: "high", label: "high" }], show_if: [], text_by_planning: {} },
];

describe("wizard reducer", () => {
  it("walks through the questions and finishes after the last one", () => {
    let s = reduce(initialState, { type: "start", sessionId: "s1" });
    expect(s.stage).toBe("question");
    expect(isAnswered(s, questions[0])).toBe(false);
    s = reduce(s, { type: "answer", key: "planning", value: "both" });
    expect(isAnswered(s, questions[0])).toBe(true);
    s = reduce(s, { type: "next", total: 3, from: s.index });
    expect(s.index).toBe(1);
    s = reduce(s, { type: "back" });
    expect(s.index).toBe(0);
    s = reduce(s, { type: "back" });
    expect(s.index).toBe(0); // never below the first screen
    s = reduce(s, { type: "next", total: 3, from: s.index });
    s = reduce(s, { type: "next", total: 3, from: 0 }); // stale double tap: ignored
    expect(s.index).toBe(1);
    s = reduce(s, { type: "next", total: 3, from: s.index });
    expect(s.index).toBe(2);
    expect(reduce(s, { type: "goto", index: 0 })).toMatchObject({ stage: "question", index: 0, error: null });
    s = reduce(s, { type: "next", total: 3, from: s.index });
    expect(s.stage).toBe("finishing");
    s = reduce(s, { type: "finished" });
    expect(s.stage).toBe("result");
    expect(reduce(s, { type: "wants_contact", yes: true }).stage).toBe("contact");
    expect(reduce(s, { type: "wants_contact", yes: false }).stage).toBe("declined");
    expect(reduce(reduce(s, { type: "wants_contact", yes: true }), { type: "thanks" }).stage).toBe("thanks");
  });

  it("an error while finishing returns to the questions", () => {
    let s = reduce(initialState, { type: "start", sessionId: "s1" });
    s = reduce(s, { type: "finish" });
    s = reduce(s, { type: "error", message: "boom" });
    expect(s.stage).toBe("question");
    expect(s.error).toBe("boom");
    expect(reduce(s, { type: "answer", key: "planning", value: "both" }).error).toBeNull();
  });

  it("resumes at the first unanswered question", () => {
    expect(firstUnanswered(questions, {})).toBe(0);
    expect(firstUnanswered(questions, { planning: "both" })).toBe(1);
    expect(firstUnanswered(questions, { planning: "both", age_female: "na", stress: "low" })).toBe(2);
    expect(allAnswered(questions, { planning: "both", age_female: "na" })).toBe(false);
    expect(allAnswered(questions, { planning: "both", age_female: "na", stress: "low" })).toBe(true);
  });

  it("persists and restores the session", () => {
    const store = new Map<string, string>();
    const storage = {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => void store.set(k, v),
      removeItem: (k: string) => void store.delete(k),
    } as unknown as Storage;
    expect(loadStored(storage)).toBeNull();
    saveStored(storage, { sessionId: "abc", lang: "uz", answers: { planning: "both" }, finished: false });
    expect(loadStored(storage)?.answers).toEqual({ planning: "both" });
    clearStored(storage);
    expect(loadStored(storage)).toBeNull();
    storage.setItem("mf.test", "{not json");
    expect(loadStored(storage)).toBeNull();
  });
});
