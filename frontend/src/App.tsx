import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import {
  AdminRoute,
  InvestigatorRoute,
  ProtectedRoute
} from "./components/auth/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { BaseLayout } from "./layouts/BaseLayout";
import { AccessDeniedPage } from "./pages/AccessDeniedPage";
import { AdminDashboardPage } from "./pages/AdminDashboardPage";
import { ClaimDetailsPage } from "./pages/ClaimDetailsPage";
import { ClaimsListPage } from "./pages/ClaimsListPage";
import { DesignSystemPage } from "./pages/DesignSystemPage";
import { FoundationPage } from "./pages/FoundationPage";
import { InvestigationDetailPage } from "./pages/InvestigationDetailPage";
import { InvestigationsListPage } from "./pages/InvestigationsListPage";
import { InvestigatorDashboardPage } from "./pages/InvestigatorDashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { NetworkExplorerPage } from "./pages/NetworkExplorerPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ReportingCentrePage } from "./pages/ReportingCentrePage";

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
                <AdminDashboardPage />
              </AdminRoute>
            }
          />
          <Route
            path="/investigator"
            element={
              <InvestigatorRoute>
                <InvestigatorDashboardPage />
              </InvestigatorRoute>
            }
          />
          <Route
            path="/claims"
            element={
              <ProtectedRoute allowedRoles={["admin", "investigator"]}>
                <BaseLayout>
                  <ClaimsListPage />
                </BaseLayout>
              </ProtectedRoute>
            }
          />
          <Route
            path="/claims/:claimId"
            element={
              <ProtectedRoute allowedRoles={["admin", "investigator"]}>
                <BaseLayout>
                  <ClaimDetailsPage />
                </BaseLayout>
              </ProtectedRoute>
            }
          />
          <Route
            path="/network"
            element={
              <ProtectedRoute allowedRoles={["admin", "investigator"]}>
                <BaseLayout>
                  <NetworkExplorerPage />
                </BaseLayout>
              </ProtectedRoute>
            }
          />
          <Route
            path="/investigations"
            element={
              <ProtectedRoute allowedRoles={["admin", "investigator"]}>
                <BaseLayout>
                  <InvestigationsListPage />
                </BaseLayout>
              </ProtectedRoute>
            }
          />
          <Route
            path="/investigations/:invId"
            element={
              <ProtectedRoute allowedRoles={["admin", "investigator"]}>
                <BaseLayout>
                  <InvestigationDetailPage />
                </BaseLayout>
              </ProtectedRoute>
            }
          />
          <Route
            path="/reports"
            element={
              <ProtectedRoute allowedRoles={["admin", "investigator"]}>
                <BaseLayout>
                  <ReportingCentrePage />
                </BaseLayout>
              </ProtectedRoute>
            }
          />
          <Route
            path="/notifications"
            element={
              <ProtectedRoute allowedRoles={["admin", "investigator"]}>
                <BaseLayout>
                  <NotificationsPage />
                </BaseLayout>
              </ProtectedRoute>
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
