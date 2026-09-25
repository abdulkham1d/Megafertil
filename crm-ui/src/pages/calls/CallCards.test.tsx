import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { CallListItem } from "../../api/types";
import { renderWithProviders } from "../../test/render";
import { CallCards } from "./CallCards";

const base: CallListItem = {
  id: 9,
  started_at: "2026-09-19T00:57:00+05:00",
  ended_at: "2026-09-19T01:00:15+05:00",
  direction: "inbound",
  from_number: "+998900000000",
  to_number: "+998711111111",
  caller_number: "+998900000000",
  language_detected: "ru",
  outcome: "recommend_product",
  final_state: "CLOSE",
  duration_s: 195,
  has_recording: true,
  has_escalation: false,
  open_escalations: 0,
  needs_review: false,
  turns_count: 21,
  lead_name: "Дилноза",
};

const escalated: CallListItem = {
  ...base,
  id: 4,
  outcome: "escalate_human",
  has_recording: false,
  has_escalation: true,
  open_escalations: 1,
  duration_s: null,
  lead_name: null,
};

describe("CallCards (calls list on a phone)", () => {
  it("renders one card per call whose link opens the call", () => {
    renderWithProviders(<CallCards calls={[base, escalated]} />);
    const cards = within(screen.getByTestId("calls-cards")).getAllByRole("listitem");
    expect(cards).toHaveLength(2);
    const link = within(cards[0]!).getByRole("link");
    expect(link).toHaveAttribute("href", "/calls/9");
    expect(link).toHaveTextContent("#9");
    expect(within(cards[1]!).getByRole("link")).toHaveAttribute("href", "/calls/4");
  });

  it("shows caller, direction, language, duration, turns, outcome, recording and lead", () => {
    renderWithProviders(<CallCards calls={[base]} />);
    const card = screen.getByRole("listitem");
    expect(within(card).getByText("+998900000000")).toBeInTheDocument();
    expect(within(card).getByText("Входящий · рус · 3:15 · 21 реплика")).toBeInTheDocument();
    expect(within(card).getByText("Рекомендован препарат")).toBeInTheDocument();
    expect(within(card).getByText("Есть запись")).toHaveClass("sr-only");
    expect(within(card).getByText("Дилноза")).toBeInTheDocument();
    expect(within(card).queryByText(/Эскалация/)).toBeNull();
  });

  it("names an open escalation and leaves out what the call does not have", () => {
    renderWithProviders(<CallCards calls={[escalated]} />);
    const card = screen.getByRole("listitem");
    expect(within(card).getByText("Эскалация открыта")).toBeInTheDocument();
    expect(within(card).getByText("Передан консультанту")).toBeInTheDocument();
    expect(within(card).getByText("Входящий · рус · 21 реплика")).toBeInTheDocument();
    expect(within(card).queryByText("Есть запись")).toBeNull();
    expect(within(card).queryByText("Лид:")).toBeNull();
  });

  it.each([
    [0, "0 реплик"],
    [1, "1 реплика"],
    [2, "2 реплики"],
    [5, "5 реплик"],
    [21, "21 реплика"],
  ])("agrees the turn count with %i", (count, text) => {
    renderWithProviders(<CallCards calls={[{ ...escalated, turns_count: count }]} />);
    expect(within(screen.getByRole("listitem")).getByText(`Входящий · рус · ${text}`)).toBeInTheDocument();
  });

  it("says so when nothing matches the filters", () => {
    renderWithProviders(<CallCards calls={[]} />);
    expect(screen.getByTestId("calls-cards")).toHaveTextContent("Ничего не найдено");
  });
});
