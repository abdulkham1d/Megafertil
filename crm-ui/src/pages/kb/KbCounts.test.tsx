import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { KbMeta } from "../../api/types";
import { KbCounts } from "./KbCounts";

const all = (n: number): KbMeta["counts"] => ({
  total: n,
  needs_review: n,
  approved: n,
  uz_draft: n,
  uz_approved: n,
});

// Russian plural forms: 1 and 21 are "one", 2 is "few", 0 and 5 are "many"
const expected: Record<number, string[]> = {
  0: ["0 записей", "0 ожидают проверки", "0 русских утверждено", "0 узбекских черновиков", "0 узбекских утверждено"],
  1: ["1 запись", "1 ожидает проверки", "1 русский утверждён", "1 узбекский черновик", "1 узбекский утверждён"],
  2: ["2 записи", "2 ожидают проверки", "2 русских утверждено", "2 узбекских черновика", "2 узбекских утверждено"],
  5: ["5 записей", "5 ожидают проверки", "5 русских утверждено", "5 узбекских черновиков", "5 узбекских утверждено"],
  21: ["21 запись", "21 ожидает проверки", "21 русский утверждён", "21 узбекский черновик", "21 узбекский утверждён"],
};

describe("KbCounts (the KB list summary)", () => {
  it.each([0, 1, 2, 5, 21])("agrees every count with %i", (n) => {
    render(<KbCounts counts={all(n)} />);
    const items = within(screen.getByTestId("kb-counts")).getAllByTestId(/^kb-count-/);
    expect(items.map((item) => item.textContent)).toEqual(expected[n]);
  });

  it("keeps the number bold and each count in its own item", () => {
    render(<KbCounts counts={{ total: 624, needs_review: 7, approved: 3, uz_draft: 22, uz_approved: 11 }} />);
    const counts = screen.getByTestId("kb-counts");
    expect(within(counts).getByTestId("kb-count-total")).toHaveTextContent("624 записи");
    expect(within(counts).getByTestId("kb-count-uz_draft")).toHaveTextContent("22 узбекских черновика");
    expect(within(counts).getByText("624").tagName).toBe("B");
    expect(within(counts).getByText("11").tagName).toBe("B");
  });
});
