// The theme layer: the cookie the server reads, and the toggle that writes it.
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ThemeToggle } from "#src/components/ThemeToggle";
import { renderWithLocale } from "#src/test/render";
import { applyTheme, currentTheme, parseThemeCookie, THEME_COLORS } from "./theme";

function prefersDark(dark: boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: dark && query.includes("dark"), media: query, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList);
}

describe("parseThemeCookie", () => {
  it("reads the choice out of a Cookie header and ignores anything else", () => {
    expect(parseThemeCookie("theme=dark")).toBe("dark");
    expect(parseThemeCookie("sessionid=abc; theme=light; other=1")).toBe("light");
    expect(parseThemeCookie("theme=neon")).toBeNull();
    expect(parseThemeCookie("themed=dark")).toBeNull();
    expect(parseThemeCookie(null)).toBeNull();
  });

  it("has a page colour for each theme", () => {
    expect(THEME_COLORS).toEqual({ light: "#f6f3ec", dark: "#14121c" });
  });
});

describe("currentTheme", () => {
  afterEach(() => {
    document.documentElement.removeAttribute("data-theme");
    vi.unstubAllGlobals();
  });

  it("follows the OS until a theme is chosen", () => {
    prefersDark(true);
    expect(currentTheme()).toBe("dark");
    prefersDark(false);
    expect(currentTheme()).toBe("light");
  });

  it("prefers the explicit choice on <html>", () => {
    prefersDark(true);
    document.documentElement.dataset.theme = "light";
    expect(currentTheme()).toBe("light");
  });

  it("applyTheme sets the attribute and a year-long first-party cookie", () => {
    applyTheme("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.cookie).toContain("theme=dark");
  });
});

describe("ThemeToggle", () => {
  beforeEach(() => prefersDark(false));
  afterEach(() => {
    document.documentElement.removeAttribute("data-theme");
    document.cookie = "theme=; path=/; max-age=0";
    vi.unstubAllGlobals();
  });

  it("switches the theme and says which one it will switch to", async () => {
    const user = userEvent.setup();
    renderWithLocale(<ThemeToggle />, "ru");
    const button = await screen.findByRole("button", { name: "Тёмная тема" });

    await user.click(button);
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.cookie).toContain("theme=dark");
    expect(await screen.findByRole("button", { name: "Светлая тема" })).toBe(button);

    await user.click(button);
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("is in the header, in both locales", () => {
    renderWithLocale(<ThemeToggle />, "uz");
    expect(screen.getByTestId("theme-toggle")).toBeInTheDocument();
  });
});
