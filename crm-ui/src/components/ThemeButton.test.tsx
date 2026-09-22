import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { renderWithProviders } from "../test/render";
import { currentTheme, THEME_KEY } from "../lib/theme";
import { ThemeButton } from "./ThemeButton";

function prefersDark(dark: boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: dark && query.includes("dark"), media: query, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList);
}

describe("ThemeButton", () => {
  afterEach(() => {
    document.documentElement.removeAttribute("data-theme");
    localStorage.removeItem(THEME_KEY);
    vi.unstubAllGlobals();
  });

  it("follows the OS until the consultant switches, then remembers the choice", async () => {
    prefersDark(true);
    expect(currentTheme()).toBe("dark");
    const user = userEvent.setup();
    renderWithProviders(<ThemeButton />);

    const button = await screen.findByRole("button", { name: "Светлая тема" });
    await user.click(button);
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(localStorage.getItem(THEME_KEY)).toBe("light");
    expect(await screen.findByRole("button", { name: "Тёмная тема" })).toBe(button);

    await user.click(button);
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem(THEME_KEY)).toBe("dark");
  });
});
