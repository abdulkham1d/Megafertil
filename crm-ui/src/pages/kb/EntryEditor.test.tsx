import { screen, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { KbEntry } from "../../api/types";
import { renderWithProviders } from "../../test/render";
import { EntryEditor } from "./EntryEditor";

const base: KbEntry = {
  id: 1,
  number: 512,
  section: "Приём, дозировки, безопасность и совместимость",
  question_ru: "Как правильно хранить препарат?",
  answer_ru: "В сухом месте при температуре не выше 25°C.",
  question_uz: "",
  answer_uz: "",
  risk_tier: 1,
  needs_review: false,
  review_note: "",
  approved: false,
  approved_by: null,
  approved_at: null,
  active: true,
  uz_status: "missing",
  uz_approved_by: null,
  uz_approved_at: null,
  events: [],
  can: { draft_uz: true, approve_uz: false, approve: false, clear_needs_review: false },
};

const adminCan = { draft_uz: true, approve_uz: true, approve: true, clear_needs_review: true };

function setup(entry: KbEntry, busy = false) {
  const handlers = {
    onSaveDraft: vi.fn(),
    onApproveUz: vi.fn(),
    onApproveRu: vi.fn(),
    onClearReview: vi.fn(),
  };
  renderWithProviders(<EntryEditor entry={entry} busy={busy} {...handlers} />);
  return handlers;
}

describe("EntryEditor", () => {
  it("shows the Russian text read-only and the Uzbek fields editable", () => {
    setup(base);
    expect(screen.getByTestId("question-ru")).toHaveTextContent(base.question_ru);
    expect(screen.getByTestId("answer-ru")).toHaveTextContent(base.answer_ru);
    // no editable control holds the Russian text
    const textareas = screen.getAllByRole("textbox");
    expect(textareas).toHaveLength(2);
    expect(screen.getByLabelText("Вопрос", { selector: "#question-uz" })).not.toHaveAttribute("readonly");
    expect(screen.getByLabelText("Ответ", { selector: "#answer-uz" })).not.toHaveAttribute("readonly");
  });

  it("consultant: save is enabled once the draft changes, approvals are not offered", async () => {
    const user = userEvent.setup();
    const handlers = setup(base);
    const save = screen.getByRole("button", { name: "Сохранить черновик UZ" });
    expect(save).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Утвердить узбекский текст" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Утвердить русский текст" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Снять флаг проверки" })).toBeNull();

    await user.type(screen.getByLabelText("Вопрос", { selector: "#question-uz" }), "Preparatni qanday saqlash kerak?");
    await user.type(screen.getByLabelText("Ответ", { selector: "#answer-uz" }), "Quruq joyda. ");
    expect(screen.getByText("Есть несохранённые изменения")).toBeInTheDocument();
    expect(save).toBeEnabled();
    await user.click(save);
    expect(handlers.onSaveDraft).toHaveBeenCalledWith({
      question_uz: "Preparatni qanday saqlash kerak?",
      answer_uz: "Quruq joyda. ",
    });
  });

  it("Ctrl+S saves a dirty draft", async () => {
    const user = userEvent.setup();
    const handlers = setup(base);
    await user.type(screen.getByLabelText("Вопрос", { selector: "#question-uz" }), "q");
    fireEvent.keyDown(window, { key: "s", ctrlKey: true });
    expect(handlers.onSaveDraft).toHaveBeenCalledTimes(1);
    fireEvent.keyDown(window, { key: "s", ctrlKey: true }); // still dirty: saves again
    expect(handlers.onSaveDraft).toHaveBeenCalledTimes(2);
  });

  it("admin: approve UZ needs saved Uzbek text, approve RU and clear flag follow the state", async () => {
    const user = userEvent.setup();
    const handlers = setup({ ...base, can: adminCan, needs_review: true, review_note: "Гарантия." });
    const approveUz = screen.getByRole("button", { name: "Утвердить узбекский текст" });
    const approveRu = screen.getByRole("button", { name: "Утвердить русский текст" });
    const clear = screen.getByRole("button", { name: "Снять флаг проверки" });
    expect(approveUz).toBeDisabled(); // no Uzbek text yet
    expect(approveUz).toHaveAttribute("title", "Сначала заполните вопрос и ответ на узбекском");
    expect(approveRu).toBeEnabled();
    expect(clear).toBeEnabled();
    expect(screen.getByTestId("review-note")).toHaveTextContent("Гарантия.");

    await user.click(approveRu);
    expect(handlers.onApproveRu).toHaveBeenCalledTimes(1);
    await user.click(clear);
    expect(handlers.onClearReview).toHaveBeenCalledTimes(1);
  });

  it("admin: a saved draft can be approved, an approved text cannot be approved twice", async () => {
    const user = userEvent.setup();
    const draft: KbEntry = {
      ...base,
      can: adminCan,
      question_uz: "Savol",
      answer_uz: "Javob",
      uz_status: "draft",
      approved: true,
      approved_by: "admin",
      approved_at: "2026-09-19T10:00:00+05:00",
    };
    const handlers = setup(draft);
    const approveUz = screen.getByRole("button", { name: "Утвердить узбекский текст" });
    expect(approveUz).toBeEnabled();
    await user.click(approveUz);
    expect(handlers.onApproveUz).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Утвердить русский текст" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Снять флаг проверки" })).toBeDisabled();

    // editing an approved text: approve is blocked until the draft is saved
    await user.type(screen.getByLabelText("Ответ", { selector: "#answer-uz" }), "!");
    expect(approveUz).toBeDisabled();
    expect(approveUz).toHaveAttribute("title", "Есть несохранённые изменения");
  });

  it("read-only for a user without the draft permission", () => {
    setup({ ...base, can: { ...base.can, draft_uz: false } });
    expect(screen.getByLabelText("Вопрос", { selector: "#question-uz" })).toHaveAttribute("readonly");
    expect(screen.queryByRole("button", { name: "Сохранить черновик UZ" })).toBeNull();
  });

  it("busy state disables the actions", () => {
    setup({ ...base, can: adminCan, question_uz: "S", answer_uz: "J", uz_status: "draft" }, true);
    expect(screen.getByRole("button", { name: "Сохранение…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Утвердить узбекский текст" })).toBeDisabled();
  });
});
