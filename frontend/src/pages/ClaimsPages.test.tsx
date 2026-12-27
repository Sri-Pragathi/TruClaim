import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ClaimDetailsPage } from "./ClaimDetailsPage";
import { ClaimsListPage } from "./ClaimsListPage";

const ADMIN_USER = {
  id: 1,
  email: "admin@truclaim.org",
  full_name: "Claims Admin",
  role: "admin",
  permissions: [
    "claims:all:view",
    "claims:create",
    "claims:edit",
    "claims:status:update",
    "claims:assign"
  ],
  is_active: true,
  created_at: null,
  last_login_at: null
};

const SAMPLE_CLAIM_DETAIL = {
  id: 42,
  claim_number: "CLM-2026-0042",
  status: "under_review",
  allowed_transitions: ["flagged", "approved"],
  is_synthetic: true,
  created_at: "2026-10-01T00:00:00Z",
  updated_at: "2026-10-02T00:00:00Z",
  patient: {
    id: 1,
    external_patient_ref: "SYN-PAT-001",
    age_band: "45-54",
    gender: "female",
    region: "south"
  },
  hospital: {
    id: 1,
    hospital_code: "HOSP-1",
    name: "Metro Hospital",
    facility_type: "acute_care",
    city: "Bengaluru",
    region: "south"
  },
  providers: [],
  hospitalization: {
    admission_date: "2026-10-01T00:00:00Z",
    discharge_date: "2026-10-05T00:00:00Z",
    length_of_stay_days: 4,
    admission_type: "emergency",
    primary_diagnosis_code: "I21.9",
    secondary_diagnosis_codes: [],
    procedure_codes: []
  },
  financials: {
    total_billed_amount: "45000.00",
    approved_amount: null,
    policy: null
  },
  items: [],
  status_history: [
    {
      id: 1,
      previous_status: null,
      new_status: "submitted",
      reason: "Initial submission",
      changed_at: "2026-10-01T00:00:00Z",
      changed_by: null
    }
  ],
  investigation_assignment: null,
  documents: [],
  risk_assessment: null,
  detection_signals: []
};

describe("ClaimsListPage & ClaimDetailsPage", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    window.sessionStorage.clear();
  });

  it("renders ClaimsListPage, filters, and opens New Claim modal with validation", async () => {
    window.sessionStorage.setItem("truclaim_session_token", "admin-jwt");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return Promise.resolve(
          new Response(JSON.stringify({ status: "ok", user: ADMIN_USER }), {
            status: 200,
            headers: { "Content-Type": "application/json" }
          })
        );
      }
      if (url.includes("/claims/metadata")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "ok",
              hospitals: [{ id: 1, hospital_code: "H1", name: "Metro Hospital" }],
              providers: [],
              patients: [
                {
                  id: 1,
                  external_patient_ref: "SYN-PAT-001",
                  age_band: "45-54",
                  gender: "female",
                  region: "south"
                }
              ],
              policies: [],
              investigators: [
                { id: 2, full_name: "Inv One", email: "inv1@truclaim.org" }
              ],
              statuses: ["submitted", "under_review", "flagged"]
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: "ok",
            claims: [
              {
                id: 42,
                claim_number: "CLM-2026-0042",
                patient_ref: "SYN-PAT-001",
                hospital: { id: 1, name: "Metro Hospital", hospital_code: "H1" },
                admission_date: "2026-10-01T00:00:00Z",
                discharge_date: "2026-10-05T00:00:00Z",
                length_of_stay_days: 4,
                primary_diagnosis_code: "I21.9",
                total_billed_amount: "45000.00",
                status: "under_review",
                risk_category: null,
                overall_score: null,
                assigned_investigator: null,
                updated_at: "2026-10-02T00:00:00Z"
              }
            ],
            pagination: { page: 1, per_page: 10, total: 1, total_pages: 1 }
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );
    });

    render(
      <AuthProvider>
        <MemoryRouter>
          <ClaimsListPage />
        </MemoryRouter>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("CLM-2026-0042")).toBeInTheDocument();
    });
    expect(screen.getAllByText("Metro Hospital").length).toBeGreaterThanOrEqual(1);

    // Open New Claim modal and verify validation
    fireEvent.click(screen.getByRole("button", { name: "New Claim" }));
    expect(
      screen.getByRole("heading", { name: "New Hospitalization Claim" })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Create Claim" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Admission and discharge dates are required."
    );
  });

  it("renders ClaimDetailsPage sections, status confirmation, and assignment controls", async () => {
    window.sessionStorage.setItem("truclaim_session_token", "admin-jwt");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return Promise.resolve(
          new Response(JSON.stringify({ status: "ok", user: ADMIN_USER }), {
            status: 200,
            headers: { "Content-Type": "application/json" }
          })
        );
      }
      if (url.includes("/claims/metadata")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "ok",
              hospitals: [],
              providers: [],
              patients: [],
              policies: [],
              investigators: [
                { id: 2, full_name: "Inv One", email: "inv1@truclaim.org" }
              ],
              statuses: ["submitted", "under_review", "flagged"]
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({ status: "ok", claim: SAMPLE_CLAIM_DETAIL }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );
    });

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={["/claims/42"]}>
          <Routes>
            <Route path="/claims/:claimId" element={<ClaimDetailsPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "CLM-2026-0042" })
      ).toBeInTheDocument();
    });
    expect(screen.getByText("1. Claim Overview")).toBeInTheDocument();
    expect(screen.getByText("2. Patient Information")).toBeInTheDocument();
    expect(screen.getByText("8. Status History")).toBeInTheDocument();
    expect(screen.getByText("9. Investigation Assignment")).toBeInTheDocument();

    // Risk Assessment & Detection Signals should NOT render when null/empty
    expect(screen.queryByText("11. Risk Assessment")).not.toBeInTheDocument();
    expect(screen.queryByText("12. Detection Signals")).not.toBeInTheDocument();

    // Open status transition confirmation modal
    fireEvent.click(screen.getByRole("button", { name: "Update Status" }));
    expect(
      screen.getByRole("heading", { name: "Confirm Claim Status Change" })
    ).toBeInTheDocument();
  });
});
