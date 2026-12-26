import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { InvestigatorDashboardPage } from "./InvestigatorDashboardPage";

class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}

describe("InvestigatorDashboardPage", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    globalThis.ResizeObserver = ResizeObserverMock as unknown as typeof ResizeObserver;
  });

  afterEach(() => {
    vi.restoreAllMocks();
    window.sessionStorage.clear();
  });

  it("renders Unified Investigator Command Centre with honest empty states", async () => {
    window.sessionStorage.setItem("truclaim_session_token", "inv-jwt");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "ok",
              user: {
                id: 2,
                email: "priya@truclaim.org",
                full_name: "Dr. Priya Nair",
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
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: "ok",
            kpis: {
              total_assigned_claims: 0,
              pending_investigations: 0,
              active_investigations: 0,
              high_risk_assigned_claims: 0,
              critical_risk_assigned_claims: 0,
              completed_investigations: 0
            },
            investigation_progress: [],
            risk_breakdown: [],
            assigned_queue: [],
            recent_activity: [],
            notifications: []
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );
    });

    render(
      <AuthProvider>
        <MemoryRouter>
          <InvestigatorDashboardPage />
        </MemoryRouter>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Welcome, Dr. Priya Nair")).toBeInTheDocument();
    });
    expect(screen.getByText("Total Assigned Claims")).toBeInTheDocument();
    expect(screen.getByText("No Assigned Claims Yet")).toBeInTheDocument();
    expect(screen.getByText("No Assigned Investigations Yet")).toBeInTheDocument();
  });

  it("renders assigned queue items, opens quick inspect modal, and handles error state", async () => {
    window.sessionStorage.setItem("truclaim_session_token", "inv-jwt");
    let failDashboard = false;

    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "ok",
              user: {
                id: 2,
                email: "priya@truclaim.org",
                full_name: "Dr. Priya Nair",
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
      }
      if (failDashboard) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "error",
              error: "server_error",
              message: "Investigator queue unavailable."
            }),
            { status: 500, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: "ok",
            kpis: {
              total_assigned_claims: 1,
              pending_investigations: 0,
              active_investigations: 1,
              high_risk_assigned_claims: 0,
              critical_risk_assigned_claims: 1,
              completed_investigations: 0
            },
            investigation_progress: [{ status: "in_progress", count: 1 }],
            risk_breakdown: [{ category: "Critical", count: 1 }],
            assigned_queue: [
              {
                investigation_id: 10,
                claim_id: 101,
                claim_number: "CLM-2026-777",
                admission_date: null,
                discharge_date: null,
                length_of_stay_days: 5,
                primary_diagnosis_code: "I21.9",
                total_billed_amount: "84500.00",
                claim_status: "flagged",
                investigation_status: "in_progress",
                priority: "critical",
                escalated_to_admin: false,
                risk_category: "Critical",
                overall_score: "91.00",
                opened_at: null
              }
            ],
            recent_activity: [],
            notifications: []
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );
    });

    render(
      <AuthProvider>
        <MemoryRouter>
          <InvestigatorDashboardPage />
        </MemoryRouter>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("CLM-2026-777")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Quick Inspect" }));
    expect(screen.getByRole("dialog")).toHaveTextContent("Claim CLM-2026-777");
    fireEvent.click(screen.getByRole("button", { name: "Close" }));

    // Trigger mobile sidebar drawer
    fireEvent.click(screen.getByRole("button", { name: "Open investigator menu" }));
    expect(
      screen.getByRole("button", { name: "Close investigator menu" })
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close investigator menu" }));

    // Trigger error state on refresh
    failDashboard = true;
    fireEvent.click(screen.getByRole("button", { name: "Refresh Queue" }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Investigator queue unavailable."
      );
    });
  });
});
