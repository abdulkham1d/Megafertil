import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router";
import { useTranslation } from "react-i18next";
import { AuthProvider } from "./auth/AuthContext";
import { RequireAuth } from "./auth/RequireAuth";
import { Layout } from "./components/Layout";
import { CallPage } from "./pages/calls/CallPage";
import { CallsListPage } from "./pages/calls/CallsListPage";
import { KbEntryPage } from "./pages/kb/KbEntryPage";
import { KbListPage } from "./pages/kb/KbListPage";
import { LoginPage } from "./pages/LoginPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false, staleTime: 10_000 },
  },
});

function NotFound() {
  const { t } = useTranslation();
  return <p className="muted pad">{t("app.notFound")}</p>;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<RequireAuth />}>
              <Route element={<Layout />}>
                <Route index element={<Navigate to="/kb" replace />} />
                <Route path="/kb" element={<KbListPage />} />
                <Route path="/kb/:number" element={<KbEntryPage />} />
                <Route path="/calls" element={<CallsListPage />} />
                <Route path="/calls/:id" element={<CallPage />} />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Route>
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
