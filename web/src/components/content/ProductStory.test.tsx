import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { ProductBlock } from "#src/lib/api";
import { renderWithLocale } from "#src/test/render";
import { HowItWorksStrip, ProductStory, firstParagraph } from "./ProductStory";

const block = (kind: ProductBlock["kind"], slug: string, sources: number[], text = `Текст ${slug}.`): ProductBlock => ({
  kind,
  slug,
  title: `Заголовок ${slug}`,
  text,
  source_kb: sources,
});

const blocks: ProductBlock[] = [
  block("mechanism", "capsules", [72, 213], "Три капсулы.\n\nВторой абзац."),
  block("mechanism", "synergy", [179]),
  ...Array.from({ length: 6 }, (_, i) => block("component", `c${i}`, [100 + i])),
  block("comparison", "folic-acid", [161, 224]),
  block("audience", "men", [162]),
  block("audience", "women", [163]),
  block("course", "course", [3]),
  block("safety", "safety", [616]),
];

describe("ProductStory", () => {
  it("renders every kind that has blocks, in page order, with the KB chips", () => {
    renderWithLocale(<ProductStory blocks={blocks} />, "ru");
    const headings = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(headings).toEqual([
      "Почему три капсулы, а не одна",
      "Что делает каждый компонент",
      "Фолиевая кислота или Quatrefolic®",
      "Что получает мужчина и что — женщина",
      "Курс и безопасность",
    ]);
    const capsules = screen.getByTestId("block-capsules");
    expect(within(capsules).queryByTestId("kb-chips")).toBeNull(); // no Q-numbers on the site
    expect(capsules).not.toHaveTextContent(/Q\d/);
    expect(within(capsules).getAllByRole("paragraph")).toHaveLength(2);
  });

  it("features the first four components and folds the rest behind a disclosure", () => {
    renderWithLocale(<ProductStory blocks={blocks} />, "ru");
    const rest = screen.getByTestId("components-rest");
    expect(rest.tagName).toBe("DETAILS");
    expect(rest).toHaveTextContent("Показать все 6 компонентов");
    expect(within(rest).getAllByRole("heading", { level: 3 })).toHaveLength(2);
    expect(screen.getByTestId("block-c0").querySelector("h3")).toHaveClass("text-xl");
  });

  it("renders nothing without blocks and only the present kinds otherwise", () => {
    const { container } = renderWithLocale(<ProductStory blocks={[]} />, "uz");
    expect(container).toBeEmptyDOMElement();
    renderWithLocale(<ProductStory blocks={[block("safety", "safety", [616])]} />, "uz");
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual(["Kurs va xavfsizlik"]);
  });

  it("the home strip shows the first paragraph of each mechanism block", () => {
    renderWithLocale(<HowItWorksStrip blocks={blocks} />, "ru");
    const strip = screen.getByTestId("how-it-works-strip");
    expect(strip).toHaveTextContent("Три капсулы.");
    expect(strip).not.toHaveTextContent("Второй абзац");
    expect(firstParagraph("a\n\nb")).toBe("a");
  });
});
