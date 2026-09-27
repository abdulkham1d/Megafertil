import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { TestResult } from "#src/lib/api";
import { renderWithLocale } from "#src/test/render";
import { ContactForm } from "./ContactForm";
import { ResultView } from "./ResultView";

describe("ContactForm", () => {
  it("validates name, phone and consent before submitting a normalised phone", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    renderWithLocale(<ContactForm busy={false} onSubmit={onSubmit} />, "uz");
    await user.click(screen.getByRole("button", { name: "Yuborish" }));
    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getAllByText("Majburiy maydon").length).toBeGreaterThan(0);
    await user.type(screen.getByLabelText("Ismingiz"), "Dilnoza");
    await user.type(screen.getByLabelText("Telefon raqamingiz"), "901234567");
    expect(screen.getByLabelText("Telefon raqamingiz")).toHaveValue("+998 90 123 45 67");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Yuborish" }));
    expect(onSubmit).toHaveBeenCalledWith({ name: "Dilnoza", phone: "+998901234567", website: "" });
  });

  it("rejects a non-Uzbek phone and shows the API error", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    renderWithLocale(<ContactForm busy={false} error="Server said no" onSubmit={onSubmit} />, "ru");
    await user.type(screen.getByLabelText("Ваше имя"), "A");
    await user.type(screen.getByLabelText("Ваш телефон"), "+7 900 123 45 67");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Отправить" }));
    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByText("Введите номер, начиная с +998")).toBeInTheDocument();
    expect(screen.getAllByRole("alert").map((el) => el.textContent)).toContain("Server said no");
  });
});

const productResult: TestResult = {
  result_key: "product",
  cta: "product",
  title: "Может подойти",
  paragraphs: ["При прегравидарной подготовке…"],
  no_guarantee: "Ни один честный специалист не даёт 100% гарантии.",
  kb: [79],
};

describe("ResultView", () => {
  it("shows the KB text, the Q9 line and an order button for product results", async () => {
    const user = userEvent.setup();
    const onWantsContact = vi.fn();
    renderWithLocale(<ResultView result={productResult} onWantsContact={onWantsContact} />, "ru");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Может подойти");
    expect(screen.getByText("При прегравидарной подготовке…")).toBeInTheDocument();
    expect(screen.getByText(productResult.no_guarantee)).toBeInTheDocument();
    expect(screen.getByTestId("cta-order")).toHaveAttribute("href", "/ru/order");
    await user.click(screen.getByTestId("contact-yes"));
    expect(onWantsContact).toHaveBeenCalledWith(true);
  });

  // The title, the KB paragraphs and the Q9 line come verbatim from the API; the page's
  // own lines around them (the kicker, the disclaimer, the question) are not exempt.
  it("marks the API's result title, KB paragraphs and Q9 line data-verbatim, and only those", () => {
    renderWithLocale(<ResultView result={productResult} onWantsContact={vi.fn()} />, "ru");
    expect(screen.getByRole("heading", { level: 1 })).toHaveAttribute("data-verbatim");
    expect(screen.getByText("При прегравидарной подготовке…")).toHaveAttribute("data-verbatim");
    expect(screen.getByText(productResult.no_guarantee)).toHaveAttribute("data-verbatim");
    const verbatim = Array.from(document.querySelectorAll("[data-verbatim]")).map((el) => el.textContent);
    expect(verbatim).toEqual([productResult.title, ...productResult.paragraphs, productResult.no_guarantee]);
  });

  it("asks Ha / Yo'q straight after the result text, before the order and learn-more links", () => {
    renderWithLocale(<ResultView result={productResult} onWantsContact={vi.fn()} />, "ru");
    const card = screen.getByTestId("contact-question");
    const follows = (a: Element, b: Element) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    expect(follows(screen.getByText(productResult.no_guarantee), card)).toBe(true);
    expect(follows(card, screen.getByTestId("cta-order"))).toBe(true);
    expect(follows(card, screen.getByTestId("cta-learn"))).toBe(true);
    expect(card).toContainElement(screen.getByTestId("contact-yes"));
    // the Ha card is the one primary action; the links below are secondary
    expect(screen.getByTestId("contact-yes")).toHaveClass("btn-primary");
    expect(screen.getByTestId("cta-order")).not.toHaveClass("btn-primary");
  });

  it("after Ha the contact form takes the card's place, still above the links", () => {
    renderWithLocale(
      <ResultView result={productResult} onWantsContact={vi.fn()} decided="yes" contact={<div data-testid="slot">form</div>} />,
      "ru",
    );
    expect(screen.queryByTestId("contact-question")).toBeNull();
    const slot = screen.getByTestId("slot");
    expect(Boolean(slot.compareDocumentPosition(screen.getByTestId("cta-order")) & Node.DOCUMENT_POSITION_FOLLOWING)).toBe(true);
  });

  // CLAUDE.md rule 3: a hard-stop (or a product result without the Q9 line, which the
  // server turns into "consult") pitches nothing, not even a link to the product page
  it("offers neither the order nor the product page on a hard-stop result, and records a No", async () => {
    const user = userEvent.setup();
    const onWantsContact = vi.fn();
    const hardStop: TestResult = { ...productResult, result_key: "specialist", cta: "consult", no_guarantee: "", kb: [43] };
    const { rerender } = renderWithLocale(<ResultView result={hardStop} onWantsContact={onWantsContact} />, "uz");
    expect(screen.queryByTestId("cta-order")).toBeNull();
    expect(screen.queryByTestId("cta-learn")).toBeNull();
    expect(linkTargets()).toEqual([]);
    await user.click(screen.getByTestId("contact-no"));
    expect(onWantsContact).toHaveBeenCalledWith(false);
    rerender(<ResultView result={hardStop} onWantsContact={onWantsContact} decided="no" />);
    expect(screen.getByTestId("declined")).toBeInTheDocument();
    expect(screen.queryByTestId("contact-yes")).toBeNull();
    expect(linkTargets()).toEqual([]);
  });

  it("keeps the product page but never offers an order on a specialist result", () => {
    const specialist: TestResult = { ...productResult, result_key: "reproductologist", cta: "specialist", no_guarantee: "", kb: [106] };
    renderWithLocale(<ResultView result={specialist} onWantsContact={vi.fn()} />, "uz");
    expect(screen.queryByTestId("cta-order")).toBeNull();
    expect(screen.getByTestId("cta-learn")).toHaveAttribute("href", "/megafertil");
    expect(linkTargets()).toEqual(["/megafertil"]);
  });

  it("offers the order and the product page on a product result", () => {
    renderWithLocale(<ResultView result={productResult} onWantsContact={vi.fn()} />, "uz");
    expect(linkTargets()).toEqual(["/order", "/megafertil"]);
  });
});

function linkTargets(): (string | null)[] {
  return screen.queryAllByRole("link").map((a) => a.getAttribute("href"));
}
