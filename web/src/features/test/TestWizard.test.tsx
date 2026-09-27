import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { TestDefinition, TestResult } from "#src/lib/api";
import { renderWithLocale } from "#src/test/render";
import { TestWizard } from "./TestWizard";
import { loadStored, saveStored } from "./wizard";

const api = vi.hoisted(() => ({
  startTestSession: vi.fn(),
  saveTestAnswers: vi.fn(),
  finishTestSession: vi.fn(),
  sendTestContact: vi.fn(),
}));
vi.mock("#src/lib/api", async (importOriginal) => ({ ...(await importOriginal<typeof import("#src/lib/api")>()), ...api }));

const definition: TestDefinition = {
  version: 1,
  draft: true,
  available: true,
  name: "Test",
  questions: [
    { key: "planning", text: "Kim rejalashtiryapti?", help: "", options: [{ key: "both", label: "Ikkalamiz" }, { key: "female", label: "Ayol" }], show_if: [], text_by_planning: {} },
    { key: "pregnant", text: "Homiladormisiz?", help: "", options: [{ key: "no", label: "Yo'q" }, { key: "yes", label: "Ha" }], show_if: [], text_by_planning: {} },
  ],
};

const result: TestResult = {
  result_key: "product",
  cta: "product",
  title: "Mos kelishi mumkin",
  paragraphs: ["Q79"],
  no_guarantee: "Q9",
  kb: [79, 9],
};

// jsdom has no layout (and no scrollIntoView): each test records the scroll requests
const originalScrollIntoView = Element.prototype.scrollIntoView;

describe("TestWizard", () => {
  beforeEach(() => {
    window.localStorage.clear();
    api.startTestSession.mockReset().mockResolvedValue({ id: "sess-1", finished: false, answered: [], result_key: null });
    api.saveTestAnswers.mockReset().mockResolvedValue({ id: "sess-1", finished: false, answered: [], result_key: null });
    api.finishTestSession.mockReset().mockResolvedValue(result);
    api.sendTestContact.mockReset().mockResolvedValue({ ok: true });
    Element.prototype.scrollIntoView = vi.fn();
  });

  afterEach(() => {
    Element.prototype.scrollIntoView = originalScrollIntoView;
    vi.unstubAllGlobals();
  });

  async function reachResult(user: ReturnType<typeof userEvent.setup>) {
    renderWithLocale(<TestWizard definition={definition} locale="uz" />, "uz");
    await user.click(screen.getByTestId("test-start"));
    await screen.findByRole("radiogroup");
    await user.click(screen.getByRole("radio", { name: "Ikkalamiz" }));
    await user.click(screen.getByTestId("test-next"));
    await user.click(screen.getByRole("radio", { name: "Yo'q" }));
    await user.click(screen.getByTestId("test-next"));
    await screen.findByTestId("test-result");
  }

  it("starts a session, autosaves every screen, finishes and shows the server result", async () => {
    const user = userEvent.setup();
    renderWithLocale(<TestWizard definition={definition} locale="uz" />, "uz");
    await user.click(screen.getByTestId("test-start"));
    await screen.findByRole("radiogroup");
    expect(api.startTestSession).toHaveBeenCalledTimes(1);
    expect(loadStored(window.localStorage)?.sessionId).toBe("sess-1");

    // "Next" without an answer stays on the screen with a hint
    await user.click(screen.getByTestId("test-next"));
    expect(screen.getByRole("alert")).toHaveTextContent("Iltimos, javob tanlang");
    expect(api.saveTestAnswers).not.toHaveBeenCalled();

    await user.click(screen.getByRole("radio", { name: "Ikkalamiz" }));
    await user.click(screen.getByTestId("test-next"));
    expect(api.saveTestAnswers).toHaveBeenLastCalledWith("sess-1", { planning: "both" });
    expect(screen.getByTestId("test-question")).toHaveAttribute("data-question", "pregnant");
    expect(loadStored(window.localStorage)?.answers).toEqual({ planning: "both" });

    await user.click(screen.getByRole("radio", { name: "Yo'q" }));
    await user.click(screen.getByTestId("test-next"));
    await screen.findByTestId("test-result");
    expect(api.finishTestSession).toHaveBeenCalledWith("sess-1", "uz");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Mos kelishi mumkin");
    expect(screen.getByText("Q9")).toBeInTheDocument();
    expect(loadStored(window.localStorage)?.finished).toBe(true);

    // Ha → contact form → thanks
    await user.click(screen.getByTestId("contact-yes"));
    await user.type(screen.getByLabelText("Ismingiz"), "Dilnoza");
    await user.type(screen.getByLabelText("Telefon raqamingiz"), "901234567");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Yuborish" }));
    await screen.findByTestId("test-thanks");
    expect(api.sendTestContact).toHaveBeenCalledWith("sess-1", { name: "Dilnoza", phone: "+998901234567", website: "", wants_contact: true });
  });

  // The question, its help line and the option labels are the client-approved definition
  // from the API: marked data-verbatim, and nothing of the wizard's own copy is.
  it("marks the API's question text, help and option labels data-verbatim", async () => {
    const user = userEvent.setup();
    const withHelp: TestDefinition = {
      ...definition,
      questions: definition.questions.map((q, i) => (i === 0 ? { ...q, help: "Bitta javob" } : q)),
    };
    renderWithLocale(<TestWizard definition={withHelp} locale="uz" />, "uz");
    await user.click(screen.getByTestId("test-start"));
    const heading = await screen.findByRole("heading", { level: 2 });
    expect(heading).toHaveTextContent("Kim rejalashtiryapti?");
    expect(heading).toHaveAttribute("data-verbatim");
    expect(screen.getByText("Bitta javob")).toHaveAttribute("data-verbatim");
    for (const label of ["Ikkalamiz", "Ayol"]) {
      expect(screen.getByText(label).closest("[data-verbatim]")).not.toBeNull();
    }
    expect(screen.getByTestId("test-next").closest("[data-verbatim]")).toBeNull();
    expect(screen.getByText("1 / 2", { exact: false }).closest("[data-verbatim]")).toBeNull();
  });

  it("resumes a stored session at the first unanswered question without a new session", async () => {
    saveStored(window.localStorage, { sessionId: "old-1", lang: "uz", answers: { planning: "female" }, finished: false });
    const user = userEvent.setup();
    renderWithLocale(<TestWizard definition={definition} locale="uz" />, "uz");
    await user.click(await screen.findByRole("button", { name: "Davom ettirish" }));
    await waitFor(() => expect(screen.getByTestId("test-question")).toHaveAttribute("data-question", "pregnant"));
    expect(api.startTestSession).not.toHaveBeenCalled();
    await user.click(screen.getByRole("radio", { name: "Ha" }));
    await user.click(screen.getByTestId("test-next"));
    await screen.findByTestId("test-result");
    expect(api.saveTestAnswers).toHaveBeenLastCalledWith("old-1", { planning: "female", pregnant: "yes" });
  });

  it("after Ha, focus moves to the contact form's name field and the form scrolls into view", async () => {
    const user = userEvent.setup();
    await reachResult(user);
    const scroll = vi.mocked(Element.prototype.scrollIntoView);
    scroll.mockClear();
    await user.click(screen.getByTestId("contact-yes"));
    const form = await screen.findByTestId("contact-form");
    await waitFor(() => expect(screen.getByLabelText("Ismingiz")).toHaveFocus());
    expect(scroll).toHaveBeenCalledWith({ behavior: "smooth", block: "start" });
    expect(scroll.mock.contexts[0]).toContainElement(form);
    // the form sits where the Ha card was, above the order and learn-more links
    expect(Boolean(form.compareDocumentPosition(screen.getByTestId("cta-learn")) & Node.DOCUMENT_POSITION_FOLLOWING)).toBe(true);
  });

  it("after Yo'q, focus moves to the confirmation, which is announced, not back to the title", async () => {
    const user = userEvent.setup();
    await reachResult(user);
    await user.click(screen.getByTestId("contact-no"));
    const declined = await screen.findByTestId("declined");
    await waitFor(() => expect(declined).toHaveFocus());
    expect(declined).toHaveAttribute("role", "status");
  });

  it("does not smooth-scroll to the contact form when the reader prefers reduced motion", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce"), media: query, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList);
    const user = userEvent.setup();
    await reachResult(user);
    await user.click(screen.getByTestId("contact-yes"));
    await waitFor(() => expect(screen.getByLabelText("Ismingiz")).toHaveFocus());
    expect(Element.prototype.scrollIntoView).toHaveBeenCalledWith({ behavior: "instant", block: "start" });
  });

  /** From the result screen: «Ha», a valid contact, send; resolves with the thank-you screen. */
  async function leaveContact(user: ReturnType<typeof userEvent.setup>) {
    await user.click(screen.getByTestId("contact-yes"));
    await user.type(screen.getByLabelText("Ismingiz"), "Dilnoza");
    await user.type(screen.getByLabelText("Telefon raqamingiz"), "901234567");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Yuborish" }));
    return screen.findByTestId("test-thanks");
  }

  const hrefs = (root: HTMLElement) => Array.from(root.querySelectorAll("a")).map((a) => a.getAttribute("href"));

  // CLAUDE.md rule 3: after a hard-stop nothing points to the product, before or after the
  // contact form. Specialist verdicts keep the product page (owner decision D32 pending).
  it.each<[string, Partial<TestResult>, string[], string[]]>([
    ["consult (hard-stop)", { result_key: "specialist", cta: "consult", no_guarantee: "", kb: [43] }, [], []],
    ["specialist", { result_key: "reproductologist", cta: "specialist", no_guarantee: "", kb: [106] }, ["/megafertil"], ["/megafertil"]],
    ["product", {}, ["/order", "/megafertil"], ["/megafertil", "/order"]],
  ])("%s: the result and the thank-you screen link only where the verdict allows", async (_, patch, onResult, onThanks) => {
    api.finishTestSession.mockResolvedValue({ ...result, ...patch });
    const user = userEvent.setup();
    await reachResult(user);
    expect(hrefs(screen.getByTestId("test-result"))).toEqual(onResult);
    expect(hrefs(await leaveContact(user))).toEqual(onThanks);
  });

  it("a failed finish shows the error and keeps the answers", async () => {
    api.finishTestSession.mockRejectedValueOnce(new Error("boom"));
    const user = userEvent.setup();
    renderWithLocale(<TestWizard definition={definition} locale="ru" />, "ru");
    await user.click(screen.getByTestId("test-start"));
    await screen.findByRole("radiogroup");
    await user.click(screen.getByRole("radio", { name: "Ikkalamiz" }));
    await user.click(screen.getByTestId("test-next"));
    await user.click(screen.getByRole("radio", { name: "Yo'q" }));
    await user.click(screen.getByTestId("test-next"));
    await screen.findByRole("alert");
    expect(screen.getByTestId("test-question")).toHaveAttribute("data-question", "pregnant");
    expect(screen.getByRole("radio", { name: "Yo'q" })).toHaveAttribute("aria-checked", "true");
  });
});
