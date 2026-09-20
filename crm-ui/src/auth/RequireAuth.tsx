import { Navigate, Outlet, useLocation } from "react-router";
import { useTranslation } from "react-i18next";
import { useAuth } from "./AuthContext";

/** Gate for every page but /login: waits for the session probe, then redirects. */
export function RequireAuth() {
  const { loading, user } = useAuth();
  const location = useLocation();
  const { t } = useTranslation();
  if (loading) return <p className="muted pad">{t("app.loading")}</p>;
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />;
  return <Outlet />;
}
