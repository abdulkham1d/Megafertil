// The home page building blocks after design audit 2: labelled rows instead of icon
// cards, staggered numerals, a fact strip that only states what is true, and the
// section rhythm / tones the pages rely on.
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Section } from "#src/components/Section";
import type { ProductMedia, Review } from "#src/lib/api";
import { renderWithLocale } from "#src/test/render";
import { AudienceBlock } from "./AudienceBlock";
import { ProcessSteps } from "./ProcessSteps";
import { TrustBlock } from "./TrustBlock";

describe("AudienceBlock", () => {
  it("renders three labelled rows and one photo, with no decorative icons", () => {
    renderWithLocale(<AudienceBlock />, "ru");
    const block = screen.getByTestId("audience");
    expect(
      within(block)
        .getAllByRole("term")
        .map((el) => el.textContent),
    ).toEqual(["Мужчинам", "Женщинам", "Парам"]);
    expect(within(block).getAllByRole("definition")).toHaveLength(3);
    expect(block.querySelectorAll("svg")).toHaveLength(0);
    expect(within(block).getByRole("img")).toHaveAttribute("alt", expect.stringContaining("45"));
  });
});

describe("ProcessSteps", () => {
  it("numbers four steps inside a staggered reveal that renders visible on the server", () => {
    renderWithLocale(<ProcessSteps />, "uz");
    const list = screen.getByTestId("process");
    expect(list.tagName).toBe("OL");
    expect(list).toHaveAttribute("data-reveal", "static");
    expect(list).not.toHaveStyle({ opacity: "0" });
    const items = within(list).getAllByRole("listitem");
    expect(items).toHaveLength(4);
    items.forEach((li, i) => expect(li.querySelector("[aria-hidden='true']")).toHaveTextContent(String(i + 1)));
    expect(within(items[0]!).getByRole("heading", { level: 3 })).toHaveTextContent("15 ta savol");
  });
});

describe("TrustBlock", () => {
  const cert = (n: number): ProductMedia => ({
    kind: "certificate",
    url: `/media/c${n}.pdf`,
    title: `Cert ${n}`,
  });
  const review: Review = {
    id: 1,
    name: "A.",
    city: "Tashkent",
    text: "ok",
    rating: 5,
    date: "2026-09-01",
  };

  it("states only the maker and the reviews policy until documents exist", () => {
    renderWithLocale(<TrustBlock media={[]} reviews={[]} />, "ru");
    const strip = screen.getByTestId("trust");
    expect(
      within(strip)
        .getAllByRole("term")
        .map((el) => el.textContent),
    ).toEqual(["Производитель", "Отзывы"]);
    expect(
      within(strip)
        .getAllByRole("definition")
        .map((el) => el.textContent),
    ).toEqual(["Perfect Pharma", "Только подтверждённые"]);
    expect(strip.querySelectorAll("svg")).toHaveLength(0);
  });

  it("adds the certificate count and the verified review count when they exist", () => {
    renderWithLocale(<TrustBlock media={[cert(1), cert(2), cert(3)]} reviews={[review]} />, "ru");
    const values = within(screen.getByTestId("trust"))
      .getAllByRole("definition")
      .map((el) => el.textContent);
    expect(values).toEqual(["Perfect Pharma", "3 сертификата опубликованы", "1 подтверждённый отзыв"]);
  });
});

describe("Section", () => {
  it("varies the rhythm, puts the title beside the content in split layout and inverts on ink", () => {
    const { container, rerender } = renderWithLocale(
      <Section title="A" space="tight">
        <p>x</p>
      </Section>,
    );
    expect(container.querySelector("section")).toHaveClass("py-12");
    rerender(
      <Section title="B" space="loose" layout="split" tone="ink">
        <p>y</p>
      </Section>,
    );
    const section = container.querySelector("section")!;
    expect(section).toHaveClass("py-24", "bg-band");
    expect(section.querySelector(".container-page")).toHaveClass("md:grid-cols-12");
    expect(screen.getByRole("heading", { level: 2 })).toHaveClass("text-on-band");
  });
});
