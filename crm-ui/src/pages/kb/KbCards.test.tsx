import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { KbListItem } from "../../api/types";
import { renderWithProviders } from "../../test/render";
import { KbCards } from "./KbCards";

const entry: KbListItem = {
  number: 65,
  section: "Эффективность",
  question_ru: "Какой шанс забеременеть?",
  risk_tier: 3,
  needs_review: true,
  approved: false,
  uz_status: "draft",
  active: true,
};

describe("KbCards (KB list on a phone)", () => {
  it("links each card to its entry and keeps the current filter", () => {
    renderWithProviders(<KbCards entries={[entry]} filterQuery="?needs_review=true" />);
    const card = within(screen.getByTestId("kb-cards")).getByRole("listitem");
    expect(card).toHaveAttribute("data-number", "65");
    expect(within(card).getByRole("link", { name: "Q65" })).toHaveAttribute("href", "/kb/65?needs_review=true");
  });

  it("shows the question, section, risk tier and every review status", () => {
    renderWithProviders(<KbCards entries={[entry]} filterQuery="" />);
    const card = screen.getByRole("listitem");
    expect(within(card).getByText("Какой шанс забеременеть?")).toHaveClass("card-text");
    expect(within(card).getByText("Эффективность")).toBeInTheDocument();
    expect(within(card).getByText("Риск 3")).toBeInTheDocument();
    expect(within(card).getByText("Требует проверки")).toBeInTheDocument();
    expect(within(card).getByText("RU не утверждён")).toBeInTheDocument();
    expect(within(card).getByText("UZ: черновик")).toBeInTheDocument();
    expect(card).not.toHaveClass("inactive");
  });

  it("marks a switched-off entry", () => {
    renderWithProviders(<KbCards entries={[{ ...entry, active: false, needs_review: false, approved: true }]} filterQuery="" />);
    const card = screen.getByRole("listitem");
    expect(card).toHaveClass("inactive");
    expect(within(card).getByText("Отключена")).toBeInTheDocument();
    expect(within(card).getByText("RU утверждён")).toBeInTheDocument();
    expect(within(card).queryByText("Требует проверки")).toBeNull();
  });
});
