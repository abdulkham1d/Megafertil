import { useQueryClient } from "@tanstack/react-query";
import { NavLink, Outlet, useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";
import { ThemeButton } from "./ThemeButton";

export function Layout() {
  const { t } = useTranslation();
  const { user, permissions, logout } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  async function onLogout() {
    await logout();
    queryClient.clear(); // nothing cached for one user may show for the next
    navigate("/login", { replace: true });
  }

  return (
    <div className="app">
      <header className="topbar">
        <span className="brand">{t("app.title")}</span>
        <nav className="nav" aria-label={t("nav.label")}>
          {permissions.kb_view && (
            <NavLink to="/kb" className={({ isActive }) => (isActive ? "active" : "")}>
              {t("nav.kb")}
            </NavLink>
          )}
          {permissions.calls_view && (
            <NavLink to="/calls" className={({ isActive }) => (isActive ? "active" : "")}>
              {t("nav.calls")}
            </NavLink>
          )}
        </nav>
        <div className="user">
          <span className="user-name" data-testid="current-user">
            {user?.username}
            {user?.role && <span className="muted user-role"> · {t(`nav.role.${user.role}`)}</span>}
          </span>
          <ThemeButton />
          <button type="button" className="link logout" onClick={onLogout}>
            {t("nav.logout")}
          </button>
        </div>
      </header>
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
