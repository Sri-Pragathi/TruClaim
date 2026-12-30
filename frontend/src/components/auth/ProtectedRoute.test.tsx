import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AdminRoute, InvestigatorRoute } from "./ProtectedRoute";
import { AuthProvider } from "../../context/AuthContext";
import { BaseLayout } from "../../layouts/BaseLayout";
import { ProtectedAreaPlaceholderPage } from "../../pages/ProtectedAreaPlaceholderPage";

function renderGuardedApp(initialPath: string) {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={[initialPath]}>
        <Routes>
          <Route path="/login" element={<div>Login Page Target</div>} />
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
        </Routes>
      </MemoryRouter>
    </AuthProvider>
  );
}

describe("Frontend RBAC ProtectedRoute & Navigation", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    window.sessionStorage.clear();
  });

  it("redirects unauthenticated user to /login", () => {
    renderGuardedApp("/admin");
    expect(screen.getByText("Login Page Target")).toBeInTheDocument();
  });

  it("blocks investigator from /admin with Access Denied and hides Admin navigation", async () => {
    window.sessionStorage.setItem("truclaim_session_token", "inv-token");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          status: "ok",
          user: {
            id: 2,
            email: "inv@truclaim.org",
            full_name: "Investigator User",
            role: "investigator",
            permissions: ["investigation:area:access"],
            is_active: true,
            created_at: null,
            last_login_at: null
          }
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    renderGuardedApp("/admin");

    await waitFor(() => {
      expect(screen.getByText("403 — Access Denied")).toBeInTheDocument();
    });
    expect(
      screen.getByRole("heading", { name: "Insufficient Permissions" })
    ).toBeInTheDocument();
  });

  it("allows admin to access /admin and shows Admin Area navigation only", async () => {
    window.sessionStorage.setItem("truclaim_session_token", "admin-token");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          status: "ok",
          user: {
            id: 1,
            email: "admin@truclaim.org",
            full_name: "Admin User",
            role: "admin",
            permissions: ["admin:area:access", "admin:users:manage"],
            is_active: true,
            created_at: null,
            last_login_at: null
          }
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    renderGuardedApp("/admin");

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Administrative Workspace" })
      ).toBeInTheDocument();
    });
    expect(
      screen.getByRole("button", { name: "User Management" })
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "My Assigned Claims" })
    ).not.toBeInTheDocument();
  });

  it("allows investigator to access /investigator and shows Investigator Area navigation only", async () => {
    window.sessionStorage.setItem("truclaim_session_token", "inv-token");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          status: "ok",
          user: {
            id: 2,
            email: "inv@truclaim.org",
            full_name: "Investigator User",
            role: "investigator",
            permissions: ["investigation:area:access", "claims:assigned:view"],
            is_active: true,
            created_at: null,
            last_login_at: null
          }
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    renderGuardedApp("/investigator");

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Investigator Workspace" })
      ).toBeInTheDocument();
    });
    expect(
      screen.getByRole("button", { name: "My Assigned Claims" })
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "User Management" })
    ).not.toBeInTheDocument();
  });
});
