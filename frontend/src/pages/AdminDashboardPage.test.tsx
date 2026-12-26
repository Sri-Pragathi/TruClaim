import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { AdminDashboardPage } from "./AdminDashboardPage";

// Recharts ResponsiveContainer relies on ResizeObserver in jsdom.
class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}

describe("AdminDashboardPage", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    globalThis.ResizeObserver = ResizeObserverMock as unknown as typeof ResizeObserver;
  });

  afterEach(() => {
    vi.restoreAllMocks();
    window.sessionStorage.clear();
  });

  it("loads and renders KPIs and honest empty states for empty database", async () => {
    window.sessionStorage.setItem("truclaim_session_token", "admin-jwt");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "ok",
              user: {
                id: 1,
                email: "admin@truclaim.org",
                full_name: "Chief Admin",
                role: "admin",
                permissions: ["admin:area:access", "admin:analytics:view", "admin:system:view"],
                is_active: true,
                created_at: null,
                last_login_at: null
              }
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: "ok",
            range: "30d",
            kpis: {
              total_claims: 0,
              claims_under_investigation: 0,
              high_critical_risk_claims: 0,
              investigations_in_progress: 0,
              total_detection_signals: 0,
              total_billed_amount: "0.00"
            },
            risk_distribution: [
              { category: "Low", count: 0 },
              { category: "Medium", count: 0 },
              { category: "High", count: 0 },
              { category: "Critical", count: 0 }
            ],
            detection_overview: [
              { engine: "rule", count: 0 },
              { engine: "ml", count: 0 },
              { engine: "anomaly", count: 0 },
              { engine: "graph", count: 0 }
            ],
            claim_trends: [],
            investigation_workload: [
              { status: "open", count: 0 },
              { status: "in_progress", count: 0 }
            ],
            recent_system_activity: [],
            notifications: []
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );
    });

    render(
      <AuthProvider>
        <MemoryRouter>
          <AdminDashboardPage />
        </MemoryRouter>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Welcome, Chief Admin")).toBeInTheDocument();
    });
    expect(screen.getByText("Total Hospitalization Claims")).toBeInTheDocument();
    expect(screen.getByText("$0.00")).toBeInTheDocument();
    expect(screen.getByText("No Claim Trend Data Yet")).toBeInTheDocument();
    expect(screen.getByText("No Risk Assessments Yet")).toBeInTheDocument();
  });

  it("displays error alert and retry control when dashboard API fails", async () => {
    window.sessionStorage.setItem("truclaim_session_token", "admin-jwt");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "ok",
              user: {
                id: 1,
                email: "admin@truclaim.org",
                full_name: "Chief Admin",
                role: "admin",
                permissions: ["admin:area:access", "admin:analytics:view", "admin:system:view"],
                is_active: true,
                created_at: null,
                last_login_at: null
              }
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: "error",
            error: "server_error",
            message: "Analytics service temporarily unavailable."
          }),
          { status: 500, headers: { "Content-Type": "application/json" } }
        )
      );
    });

    render(
      <AuthProvider>
        <MemoryRouter>
          <AdminDashboardPage />
        </MemoryRouter>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Analytics service temporarily unavailable."
      );
    });
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();

    // Verify mobile menu drawer opens cleanly
    fireEvent.click(screen.getByRole("button", { name: "Open navigation menu" }));
    expect(
      screen.getByRole("button", { name: "Close navigation menu" })
    ).toBeInTheDocument();
  });
});
