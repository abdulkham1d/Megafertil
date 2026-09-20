import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Turn } from "../../api/types";
import { renderWithProviders } from "../../test/render";
import { Transcript } from "./Transcript";

const turns: Turn[] = [
  {
    idx: 0,
    ts: "2026-09-18T10:15:00+05:00",
    offset_s: 0,
    speaker: "agent",
    text: "Здравствуйте, это голосовой помощник.",
    lang: "ru",
    intent: "",
    state: "GREETING",
    kb_entry_id: null,
    kb_number: null,
    retrieval_score: null,
    latency_ms: null,
    stages: {},
  },
  {
    idx: 1,
    ts: "2026-09-18T10:15:05+05:00",
    offset_s: 65,
    speaker: "caller",
    text: "Как хранить препарат?",
    lang: "ru",
    intent: "product_question",
    state: "QA",
    kb_entry_id: null,
    kb_number: null,
    retrieval_score: null,
    latency_ms: null,
    stages: { vad_end_ms: 650, stt_final_ms: 2455 },
  },
  {
    idx: 2,
    ts: "2026-09-18T10:15:09+05:00",
    offset_s: 69,
    speaker: "agent",
    text: "В сухом месте.",
    lang: "ru",
    intent: "",
    state: "QA",
    kb_entry_id: 42,
    kb_number: 512,
    retrieval_score: 0.934,
    latency_ms: 812,
    stages: { rules_retrieval_ms: 2, llm_first_token_ms: 1200, tts_first_chunk_ms: 108, interrupted_after_ms: 2741 },
  },
];

describe("Transcript", () => {
  it("renders one row per turn with speaker, offset and text", () => {
    renderWithProviders(<Transcript turns={turns} />);
    const rows = screen.getAllByRole("row").slice(1); // skip the header
    expect(rows).toHaveLength(3);
    expect(within(rows[0]!).getByText("Агент")).toBeInTheDocument();
    expect(within(rows[1]!).getByText("Абонент")).toBeInTheDocument();
    expect(within(rows[1]!).getByText("1:05")).toBeInTheDocument();
    expect(within(rows[1]!).getByText("Как хранить препарат?")).toBeInTheDocument();
    expect(within(rows[1]!).getByText("вопрос о препарате")).toBeInTheDocument();
    expect(within(rows[2]!).getByText("Вопросы")).toBeInTheDocument();
  });

  it("links the KB number of an agent turn to the entry page", () => {
    renderWithProviders(<Transcript turns={turns} />);
    const link = screen.getByRole("link", { name: "Q512" });
    expect(link).toHaveAttribute("href", "/kb/512");
    const rows = screen.getAllByRole("row").slice(1);
    expect(within(rows[0]!).getByText("—")).toBeInTheDocument(); // agent turn without an entry
    expect(within(rows[1]!).queryByText("—")).toBeNull(); // caller turns show nothing
  });

  it("shows score, latency and the per-stage latencies including the interruption", () => {
    renderWithProviders(<Transcript turns={turns} />);
    const rows = screen.getAllByRole("row").slice(1);
    const answer = rows[2]!;
    expect(within(answer).getByText("0.93")).toBeInTheDocument();
    expect(within(answer).getByText("812 мс")).toBeInTheDocument();
    expect(within(answer).getByText("LLM 1200")).toBeInTheDocument();
    expect(within(answer).getByText("TTS 108")).toBeInTheDocument();
    const interrupted = within(answer).getByText("прервана 2741");
    expect(interrupted).toHaveClass("stage-interrupted");
    expect(interrupted).toHaveAttribute("title", "прервана на 2741 мс");
    expect(within(rows[1]!).getByText("STT 2455")).toBeInTheDocument();
  });

  it("hides the stages column when no turn carries stages", () => {
    renderWithProviders(<Transcript turns={[turns[0]!]} />);
    expect(screen.queryByRole("columnheader", { name: "Этапы" })).toBeNull();
    expect(screen.getByRole("columnheader", { name: "База знаний" })).toBeInTheDocument();
  });

  it("says so when there are no turns", () => {
    renderWithProviders(<Transcript turns={[]} />);
    expect(screen.getByText("Реплик нет.")).toBeInTheDocument();
  });
});
