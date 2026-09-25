import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderWithLocale } from "#src/test/render";
import { Header } from "./Header";

describe("Header", () => {
  it("renders the Uzbek navigation with bare links", () => {
    renderWithLocale(<Header />, "uz", "/test");
    expect(screen.getByRole("link", { name: "Bepul test" })).toHaveAttribute("href", "/test");
    expect(screen.getByRole("link", { name: "Bepul test" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Preparat" })).toHaveAttribute("href", "/megafertil");
    // language switch keeps the current page
    expect(screen.getByRole("link", { name: "ru" })).toHaveAttribute("href", "/ru/test");
    expect(screen.getByRole("link", { name: "uz" })).toHaveAttribute("aria-current", "true");
  });

  it("renders the Russian navigation with the /ru prefix", () => {
    renderWithLocale(<Header />, "ru", "/megafertil");
    expect(screen.getByRole("link", { name: "Бесплатный тест" })).toHaveAttribute("href", "/ru/test");
    expect(screen.getByRole("link", { name: "uz" })).toHaveAttribute("href", "/megafertil");
  });

  // jsdom has no layout: this pins the classes; the phone measurement (390x844) showed the
  // language links at 32x31 and the wordmark 22px tall before they got a 40px box
  it("gives the phone header links a 40px tap target", () => {
    renderWithLocale(<Header />, "ru", "/");
    for (const name of ["uz", "ru"]) {
      expect(screen.getByRole("link", { name })).toHaveClass("min-h-10", "min-w-10", "inline-flex", "items-center", "justify-center");
    }
    expect(screen.getByRole("link", { name: /MegaFertil/ })).toHaveClass("min-h-10", "items-center");
  });

  // At 360px the row with both codes was 39px wider than the screen (measured on a build):
  // phones get one link to the other language; both codes stay from lg up.
  it("on a phone offers one link to the other language, named in that language", () => {
    renderWithLocale(<Header />, "uz", "/faq");
    const other = screen.getByRole("link", { name: "Русский" });
    expect(other).toHaveAttribute("href", "/ru/faq");
    expect(other).toHaveAttribute("lang", "ru");
    expect(other).toHaveTextContent("ru");
    expect(other).toHaveClass("lg:hidden", "min-h-10", "min-w-10");
    expect(screen.getByRole("group", { name: /til|язык/i })).toHaveClass("hidden", "lg:flex");
  });
});
