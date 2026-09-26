import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Section } from "./Section";

describe("Section", () => {
  // jsdom has no layout: this pins the classes. At 844x390 (a phone on its side) the split
  // title column is 233px wide and «спрашивают» at the fluid display-2 size (42px) is 246px:
  // the /ru FAQ teaser ran 13px out of its box. Between md and lg the split title takes the
  // 32px step of the display scale; from lg the column is wide enough for the fluid size.
  it("sets a split title a step smaller between md and lg", () => {
    render(
      <Section title="Что спрашивают чаще всего" layout="split">
        <p>body</p>
      </Section>,
    );
    expect(screen.getByRole("heading", { level: 2 })).toHaveClass("display-2", "md:max-lg:text-[2rem]");
  });

  it("leaves a stacked title at the display size", () => {
    render(
      <Section title="Qadoq">
        <p>body</p>
      </Section>,
    );
    const heading = screen.getByRole("heading", { level: 2 });
    expect(heading).toHaveClass("display-2");
    expect(heading.className).not.toMatch(/max-lg:text-/);
  });
});
