import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderWithLocale } from "#src/test/render";
import { ThemeToggle } from "./ThemeToggle";

// Behaviour (switching, labels, the cookie) is covered in src/lib/theme.test.tsx.
describe("ThemeToggle tap target", () => {
  // jsdom has no layout: this pins the classes. The phone QA (390x844 and 360x780, on a
  // build) measured the toggle at 36x44; 10px padding around the 20px glyph makes it 40
  // wide, and 2px of negative margin on each side hands those 4px back to the gaps, so the
  // glyph stays where it was and the header row ends inside the content edge as before.
  it("is at least 40x40 without widening the header row", () => {
    renderWithLocale(<ThemeToggle />, "uz");
    const button = screen.getByTestId("theme-toggle");
    expect(button).toHaveClass("!min-h-11", "!min-w-10", "!px-2.5", "-mx-0.5");
    expect(button).not.toHaveClass("!px-2");
  });
});
