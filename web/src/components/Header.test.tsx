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
});
