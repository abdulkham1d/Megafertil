// Light / dark switch in the top bar. The label says which theme the click will bring;
// until the browser has told us which one is in force (index.html may have applied a
// stored choice, otherwise the OS decides) it says only "switch the theme". On a phone
// the label folds into an icon (responsive.css); the accessible name stays the label.
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { applyTheme, currentTheme, type Theme } from "../lib/theme";

/** Moon: the click brings the dark theme. Sun: it brings the light one. */
function ThemeIcon({ target }: { target: Theme | null }) {
  return (
    <svg className="theme-icon" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
      {target === "light" ? (
        <g fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
        </g>
      ) : (
        <path
          d="M20.5 14.5A8.5 8.5 0 0 1 9.5 3.5a8.5 8.5 0 1 0 11 11z"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinejoin="round"
        />
      )}
    </svg>
  );
}

export function ThemeButton() {
  const { t } = useTranslation();
  const [theme, setTheme] = useState<Theme | null>(null);

  useEffect(() => setTheme(currentTheme()), []);

  function toggle() {
    const next: Theme = (theme ?? currentTheme()) === "dark" ? "light" : "dark";
    applyTheme(next);
    setTheme(next);
  }

  const target: Theme | null = theme === null ? null : theme === "dark" ? "light" : "dark";
  const label = target === null ? t("nav.theme.toggle") : t(`nav.theme.${target === "light" ? "toLight" : "toDark"}`);
  return (
    <button
      type="button"
      className="link theme-button"
      onClick={toggle}
      title={label}
      aria-label={label}
      data-testid="theme-button"
    >
      <ThemeIcon target={target} />
      <span className="theme-text">{label}</span>
    </button>
  );
}
