// The motion layer's contracts: server markup is fully visible, the accordion is a real
// disclosure, figures format without grouping, the page wrapper never hides the first render.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { Reveal, RevealItem } from "#src/components/Reveal";
import { Faq } from "#src/components/content/Faq";
import { NumbersBand } from "#src/components/content/NumbersBand";
import type { FaqItem } from "#src/lib/api";
import { Counter, formatFigure } from "#src/motion/Counter";
import { MotionProvider } from "#src/motion/MotionProvider";
import { PageEnter } from "#src/motion/PageEnter";
import { renderWithLocale } from "#src/test/render";

const ssr = (ui: React.ReactElement) => renderToString(<MotionProvider>{ui}</MotionProvider>);

describe("Reveal", () => {
  it("renders visible HTML on the server, staggered or not", () => {
    const html = ssr(
      <Reveal stagger as="ul">
        <RevealItem as="li">one</RevealItem>
        <RevealItem as="li">two</RevealItem>
      </Reveal>,
    );
    expect(html).toContain("<ul");
    expect(html).toContain('data-reveal="static"');
    expect(html).not.toMatch(/opacity:\s*0/);
    expect(html).not.toContain("transform");
  });

  it("stays static in the DOM when the element is already in view", () => {
    renderWithLocale(
      <Reveal testId="block">
        <p>text</p>
      </Reveal>,
    );
    expect(screen.getByTestId("block")).toHaveAttribute("data-reveal", "static");
    expect(screen.getByText("text")).toBeVisible();
  });
});

describe("Faq", () => {
  const items: FaqItem[] = [
    { id: 1, question: "Q1?", answer: "A1." },
    { id: 2, question: "Q2?", answer: "A2." },
  ];

  it("is a disclosure: buttons with aria-expanded, one open answer at a time, keyboard toggling", async () => {
    const user = userEvent.setup();
    renderWithLocale(<Faq items={items} emptyText="none" />, "ru");
    const first = screen.getByRole("button", { name: "Q1?" });
    expect(first).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("region")).not.toBeInTheDocument();

    await user.click(first);
    expect(first).toHaveAttribute("aria-expanded", "true");
    const region = screen.getByRole("region");
    expect(region).toHaveAttribute("aria-labelledby", first.id);
    expect(within(region).getByText("A1.")).toBeInTheDocument();

    const second = screen.getByRole("button", { name: "Q2?" });
    second.focus();
    await user.keyboard("{Enter}");
    expect(second).toHaveAttribute("aria-expanded", "true");
    expect(first).toHaveAttribute("aria-expanded", "false");
    expect(screen.getAllByTestId("faq-item")).toHaveLength(2);
  });

  it("renders the answers hidden on the server (closed by default)", () => {
    const html = ssr(<Faq items={items} emptyText="none" />);
    expect(html).toContain('aria-expanded="false"');
    expect(html).not.toContain("A1.");
  });
});

describe("Counter and NumbersBand", () => {
  it("formats figures without grouping and renders the final value on the server", () => {
    expect(formatFigure(400)).toBe("400");
    expect(formatFigure(6.4)).toBe("6");
    const html = ssr(<Counter value={400} suffix=" мкг" />);
    expect(html).toContain("400");
    expect(html).toContain(" мкг");
  });

  it("lists the four KB figures with their source line", () => {
    renderWithLocale(<NumbersBand />, "ru");
    const band = screen.getByTestId("numbers");
    expect(within(band).getAllByRole("listitem")).toHaveLength(4);
    expect(band).toHaveTextContent("3–6");
    expect(band).toHaveTextContent("400 мкг");
    expect(screen.getByText(/Q72/)).toBeInTheDocument();
  });
});

describe("PageEnter", () => {
  it("does not hide the first render", () => {
    const html = ssr(
      <PageEnter pathname="/">
        <p>page</p>
      </PageEnter>,
    );
    expect(html).toContain("page");
    expect(html).not.toMatch(/opacity:\s*0/);
  });
});
