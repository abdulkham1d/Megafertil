// Light / dark switch (header). The server does not know the OS preference, so the icon
// is chosen by CSS (.theme-light-only / .theme-dark-only in styles.css) and is right on
// the first paint; the label becomes specific once the browser has told us which theme is
// actually in force. Clicking writes the cookie, so the next server render matches.
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Moon, Sun } from "@phosphor-icons/react";
import { applyTheme, currentTheme, type Theme } from "#src/lib/theme";

export function ThemeToggle({ className = "" }: { className?: string }) {
  const { t } = useTranslation();
  const [theme, setTheme] = useState<Theme | null>(null);

  useEffect(() => setTheme(currentTheme()), []);

  function toggle() {
    const next: Theme = (theme ?? currentTheme()) === "dark" ? "light" : "dark";
    applyTheme(next);
    setTheme(next);
  }

  // Before the effect the theme is unknown: a plain "switch the theme" label, which is
  // true either way and never announces the wrong state.
  const label = theme === null ? t("nav.theme.toggle") : t(`nav.theme.${theme === "dark" ? "toLight" : "toDark"}`);
  // A 40px target: 10px around the 20px glyph. The 2px negative margin on each side takes
  // those 4px out of the gaps beside it, so the glyph keeps its place and the phone header
  // row is no wider (it ends exactly at the content edge at 360px).
  return (
    <button
      type="button"
      onClick={toggle}
      className={"btn-ghost !min-h-11 !min-w-10 !px-2.5 !py-2 -mx-0.5 text-ink-soft hover:text-ink " + className}
      aria-label={label}
      title={label}
      data-testid="theme-toggle"
      data-theme-state={theme ?? "unknown"}
    >
      <Moon size={20} weight="regular" aria-hidden="true" className="theme-light-only" />
      <Sun size={20} weight="regular" aria-hidden="true" className="theme-dark-only" />
    </button>
  );
}
