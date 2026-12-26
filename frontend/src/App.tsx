import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AdminRoute, InvestigatorRoute } from "./components/auth/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { BaseLayout } from "./layouts/BaseLayout";
import { AccessDeniedPage } from "./pages/AccessDeniedPage";
import { DesignSystemPage } from "./pages/DesignSystemPage";
import { FoundationPage } from "./pages/FoundationPage";
import { LoginPage } from "./pages/LoginPage";
import { ProtectedAreaPlaceholderPage } from "./pages/ProtectedAreaPlaceholderPage";
import { RegisterPage } from "./pages/RegisterPage";

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route
            path="/"
            element={
              <BaseLayout>
                <FoundationPage />
              </BaseLayout>
            }
          />
          <Route
            path="/design-system"
            element={
              <BaseLayout>
                <DesignSystemPage />
              </BaseLayout>
            }
          />
          <Route
            path="/admin"
            element={
              <AdminRoute>
                <BaseLayout>
                  <ProtectedAreaPlaceholderPage area="admin" />
                </BaseLayout>
              </AdminRoute>
            }
          />
          <Route
            path="/investigator"
            element={
              <InvestigatorRoute>
                <BaseLayout>
                  <ProtectedAreaPlaceholderPage area="investigator" />
                </BaseLayout>
              </InvestigatorRoute>
            }
          />
          <Route path="/access-denied" element={<AccessDeniedPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
