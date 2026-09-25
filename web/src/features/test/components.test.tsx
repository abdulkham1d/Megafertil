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

  it("never offers an order on specialist results and records a No", async () => {
    const user = userEvent.setup();
    const onWantsContact = vi.fn();
    const specialist: TestResult = { ...productResult, result_key: "specialist", cta: "consult", no_guarantee: "", kb: [78] };
    const { rerender } = renderWithLocale(<ResultView result={specialist} onWantsContact={onWantsContact} />, "uz");
    expect(screen.queryByTestId("cta-order")).toBeNull();
    expect(screen.getByTestId("cta-learn")).toHaveAttribute("href", "/megafertil");
    await user.click(screen.getByTestId("contact-no"));
    expect(onWantsContact).toHaveBeenCalledWith(false);
    rerender(<ResultView result={specialist} onWantsContact={onWantsContact} decided="no" />);
    expect(screen.getByTestId("declined")).toBeInTheDocument();
    expect(screen.queryByTestId("contact-yes")).toBeNull();
  });
});
