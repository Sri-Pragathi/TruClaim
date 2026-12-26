import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { LoadingSpinner } from "../ui";
import { useAuth } from "../../context/AuthContext";
import { AccessDeniedPage } from "../../pages/AccessDeniedPage";
import type { UserRole } from "../../types/auth";

export interface ProtectedRouteProps {
  children: ReactNode;
  allowedRoles?: readonly UserRole[];
  requiredPermissions?: readonly string[];
}

export function ProtectedRoute({
  children,
  allowedRoles,
  requiredPermissions
}: ProtectedRouteProps) {
  const location = useLocation();
  const {
    isAuthenticated,
    isInitializing,
    hasRole,
    hasAllPermissions
  } = useAuth();

  if (isInitializing) {
    return (
      <div
        role="status"
        className="min-h-screen flex items-center justify-center gap-3 bg-surface-canvas text-ink-secondary"
      >
        <LoadingSpinner size="md" label="Verifying access" />
        <span className="text-sm font-medium">Verifying session permissions...</span>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && allowedRoles.length > 0 && !hasRole(allowedRoles)) {
    return <AccessDeniedPage />;
  }

  if (
    requiredPermissions &&
    requiredPermissions.length > 0 &&
    !hasAllPermissions(requiredPermissions)
  ) {
    return <AccessDeniedPage />;
  }

  return <>{children}</>;
}

export function AdminRoute({ children }: { children: ReactNode }) {
  return <ProtectedRoute allowedRoles={["admin"]}>{children}</ProtectedRoute>;
}

export function InvestigatorRoute({ children }: { children: ReactNode }) {
  return (
    <ProtectedRoute allowedRoles={["investigator"]}>{children}</ProtectedRoute>
  );
}
