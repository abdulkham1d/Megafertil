// Light / dark theme. The visitor's choice is a first-party preference cookie, read on
// the server so the server-rendered <html> already carries `data-theme` — no flash of the
// wrong theme and no inline script (the CSP allows scripts from 'self' only). Without the
// cookie nothing is forced: the OS preference decides through the media query in
// styles.css, which is also what the prerendered error page falls back to.
export type Theme = "light" | "dark";

export const THEME_COOKIE = "theme";

/** <meta name="theme-color"> per theme: --color-paper of each (src/styles.css). */
export const THEME_COLORS: Record<Theme, string> = { light: "#f6f3ec", dark: "#14121c" };
const ONE_YEAR = 60 * 60 * 24 * 365;

export function isTheme(value: unknown): value is Theme {
  return value === "light" || value === "dark";
}

/** The chosen theme out of a Cookie header, or null when the visitor never picked one. */
export function parseThemeCookie(header: string | null | undefined): Theme | null {
  if (!header) return null;
  for (const part of header.split(";")) {
    const [name, ...rest] = part.trim().split("=");
    if (name !== THEME_COOKIE) continue;
    const value = rest.join("=");
    return isTheme(value) ? value : null;
  }
  return null;
}

/** What the browser is showing: the explicit choice, else the OS preference. */
export function currentTheme(): Theme {
  const chosen = document.documentElement.dataset.theme;
  if (isTheme(chosen)) return chosen;
  // matchMedia is missing in jsdom and in very old browsers: light is the safe answer.
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

/** Switch now and remember it, so the next server-rendered page starts in this theme. */
export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme;
  document.cookie = `${THEME_COOKIE}=${theme};path=/;max-age=${ONE_YEAR};samesite=lax`;
}
