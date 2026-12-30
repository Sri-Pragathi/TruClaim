import { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import {
  AdminRoute,
  InvestigatorRoute,
  ProtectedRoute
} from "./components/auth/ProtectedRoute";
import { LoadingSpinner, ToastProvider } from "./components/ui";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { BaseLayout } from "./layouts/BaseLayout";
import { AccessDeniedPage } from "./pages/AccessDeniedPage";
import { FoundationPage } from "./pages/FoundationPage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";

const AdminDashboardPage = lazy(() =>
  import("./pages/AdminDashboardPage").then((m) => ({ default: m.AdminDashboardPage }))
);
const ClaimDetailsPage = lazy(() =>
  import("./pages/ClaimDetailsPage").then((m) => ({ default: m.ClaimDetailsPage }))
);
const ClaimsListPage = lazy(() =>
  import("./pages/ClaimsListPage").then((m) => ({ default: m.ClaimsListPage }))
);
const DesignSystemPage = lazy(() =>
  import("./pages/DesignSystemPage").then((m) => ({ default: m.DesignSystemPage }))
);
const InvestigationDetailPage = lazy(() =>
  import("./pages/InvestigationDetailPage").then((m) => ({
    default: m.InvestigationDetailPage
  }))
);
const InvestigationsListPage = lazy(() =>
  import("./pages/InvestigationsListPage").then((m) => ({
    default: m.InvestigationsListPage
  }))
);
const InvestigatorDashboardPage = lazy(() =>
  import("./pages/InvestigatorDashboardPage").then((m) => ({
    default: m.InvestigatorDashboardPage
  }))
);
const NetworkExplorerPage = lazy(() =>
  import("./pages/NetworkExplorerPage").then((m) => ({ default: m.NetworkExplorerPage }))
);
const NotificationsPage = lazy(() =>
  import("./pages/NotificationsPage").then((m) => ({ default: m.NotificationsPage }))
);
const ReportingCentrePage = lazy(() =>
  import("./pages/ReportingCentrePage").then((m) => ({ default: m.ReportingCentrePage }))
);

function RootRedirect() {
  const { isAuthenticated, isInitializing, user } = useAuth();
  if (isInitializing) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface-canvas">
        <LoadingSpinner label="Verifying TruClaim session..." />
      </div>
    );
  }
  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace />;
  }
  if (user.role === "admin") {
    return <Navigate to="/admin" replace />;
  }
  if (user.role === "investigator") {
    return <Navigate to="/investigator" replace />;
  }
  return <Navigate to="/access-denied" replace />;
}

export function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <BrowserRouter>
        <Suspense
          fallback={
            <div className="flex min-h-screen items-center justify-center bg-surface-canvas">
              <LoadingSpinner label="Loading TruClaim workspace..." />
            </div>
          }
        >
          <Routes>
          <Route path="/" element={<RootRedirect />} />
          <Route
            path="/foundation"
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
        </Suspense>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  );
}

export default App;
