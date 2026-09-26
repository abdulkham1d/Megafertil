import { screen, within } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchCall } from "../../api/calls";
import type { CallDetail } from "../../api/types";
import { renderWithProviders } from "../../test/render";
import { CallPage } from "./CallPage";

vi.mock("../../api/calls", () => ({
  fetchCall: vi.fn(),
  recordingUrl: (id: number) => `/api/ui/calls/${id}/recording`,
}));

// call 9 of the demo stack as the API returns it (JSONB key order, not the intake order)
const call: CallDetail = {
  id: 9,
  started_at: "2026-09-19T00:57:00+05:00",
  ended_at: "2026-09-19T01:00:15+05:00",
  direction: "inbound",
  from_number: "+998900000000",
  to_number: "+998712000000",
  caller_number: "+998900000000",
  language_detected: "ru",
  outcome: "recommend_product",
  final_state: "CLOSE",
  duration_s: 195,
  has_recording: true,
  has_escalation: false,
  open_escalations: 0,
  needs_review: false,
  turns_count: 0,
  lead_name: null,
  intake_json: {
    planning: "both",
    diagnoses: [],
    age_female: 32,
    tests_done: ["ultrasound"],
    under_care: false,
    ivf_planned: false,
    months_trying: 8,
    previous_pregnancies: [],
  },
  lead: null,
  turns: [],
  escalations: [],
};

function renderCall(detail: CallDetail) {
  vi.mocked(fetchCall).mockResolvedValue(detail);
  renderWithProviders(
    <Routes>
      <Route path="/calls/:id" element={<CallPage />} />
    </Routes>,
    { route: `/calls/${detail.id}` },
  );
}

/** The intake as [label, value] rows, in the order shown. */
async function intakeRows(): Promise<[string, string][]> {
  const intake = await screen.findByTestId("intake");
  return Array.from(intake.children).map((row) => [
    row.querySelector("dt")?.textContent ?? "",
    row.querySelector("dd")?.textContent ?? "",
  ]);
}

describe("CallPage intake facts", () => {
  beforeEach(() => vi.mocked(fetchCall).mockReset());

  it("shows Russian labels and values in the intake order instead of schema keys", async () => {
    renderCall(call);
    expect(await intakeRows()).toEqual([
      ["Кто планирует", "оба"],
      ["Возраст женщины", "32"],
      ["Пытаются забеременеть", "8 мес."],
      ["Прошлые беременности", "—"],
      ["Диагнозы", "—"],
      ["Сделанные анализы", "УЗИ"],
      ["Наблюдаются у врача", "нет"],
      ["Планируют ЭКО / ИКСИ", "нет"],
    ]);
    const intake = screen.getByTestId("intake");
    expect(within(intake).queryByText(/planning|months_trying|\[\]|false|ultrasound/)).toBeNull();
    // the schema key stays on the row for debugging, not on screen
    expect(within(intake).getByText("Пытаются забеременеть").closest("div")).toHaveAttribute(
      "data-key",
      "months_trying",
    );
  });

  it("shows a key and a value it has no words for as they came", async () => {
    renderCall({ ...call, intake_json: { planning: "female", callback_hour: 18, note: "после 18:00" } });
    expect(await intakeRows()).toEqual([
      ["Кто планирует", "женщина"],
      ["callback_hour", "18"],
      ["note", "после 18:00"],
    ]);
  });

  it("says the intake is empty when the call has none", async () => {
    renderCall({ ...call, intake_json: {} });
    expect(await screen.findByText("Анкета пуста.")).toBeInTheDocument();
    expect(screen.queryByTestId("intake")).toBeNull();
  });
});
