// Light / dark switch in the top bar. The label says which theme the click will bring;
// until the browser has told us which one is in force (index.html may have applied a
// stored choice, otherwise the OS decides) it says only "switch the theme".
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { applyTheme, currentTheme, type Theme } from "../lib/theme";

export function ThemeButton() {
  const { t } = useTranslation();
  const [theme, setTheme] = useState<Theme | null>(null);

  useEffect(() => setTheme(currentTheme()), []);

  function toggle() {
    const next: Theme = (theme ?? currentTheme()) === "dark" ? "light" : "dark";
    applyTheme(next);
    setTheme(next);
  }

  const label = theme === null ? t("nav.theme.toggle") : t(`nav.theme.${theme === "dark" ? "toLight" : "toDark"}`);
  return (
    <button type="button" className="link" onClick={toggle} title={label} data-testid="theme-button">
      {label}
    </button>
  );
}
