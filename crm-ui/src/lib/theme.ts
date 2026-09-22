// Light / dark for the consultant UI. The choice lives in localStorage (this is a
// single-page app served as a static bundle: index.html applies it before the first
// paint). No choice means the OS preference decides, in styles.css.
export type Theme = "light" | "dark";

export const THEME_KEY = "crm-theme";

function isTheme(value: unknown): value is Theme {
  return value === "light" || value === "dark";
}

/** What the browser is showing: the explicit choice, else the OS preference. */
export function currentTheme(): Theme {
  const chosen = document.documentElement.dataset.theme;
  if (isTheme(chosen)) return chosen;
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

/** Switch now and remember it for the next visit; a blocked localStorage is not fatal. */
export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    // private mode: the switch still applies to this tab
  }
}
