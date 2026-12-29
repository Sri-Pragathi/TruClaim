import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CaseIntelligenceWorkspace } from "./CaseIntelligenceWorkspace";

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    token: "mock-jwt-token",
    isAuthenticated: true,
    user: { id: 1, full_name: "Test Investigator", email: "inv@truclaim.test", role: "investigator" },
    hasRole: () => true,
    logout: vi.fn()
  })
}));

const sampleOverview = {
  investigation_id: 7,
  status: "in_progress",
  priority: "high",
  primary_claim_id: 1,
  related_claims: [
    {
      claim_id: 1,
      claim_number: "CLM-C21-001",
      status: "under_review",
      total_billed_amount: 60000,
      length_of_stay_days: 4,
      primary_diagnosis_code: "I21.9",
      relationship_role: "primary",
      link_reason: "Primary investigation claim"
    }
  ],
  entities: {
    patients: [{ id: 1, external_patient_ref: "PAT-1", age_band: "45-54", region: "East" }],
    hospitals: [{ id: 1, hospital_code: "H1", name: "Harbor Care", city: "Boston" }],
    providers: [{ id: 1, provider_code: "P1", full_name: "Dr. Shared", specialty: "Cardiology" }],
    policies: []
  },
  objectives: [{ id: 1, title: "Verify provider billing", description: null, status: "pending", completed_at: null }],
  correlations: [
    {
      id: 11,
      investigation_id: 7,
      correlation_uid: "CORR-7-abc",
      correlation_type: "shared_provider",
      related_claim_ids: [1, 2],
      related_investigation_ids: [7],
      supporting_evidence: [],
      detection_source: "cross_claim_correlator",
      severity: "High",
      explanation: "Provider #1 appears across 2 claims.",
      verification_status: "unverified",
      verified_at: null,
      detected_at: "2026-12-29T10:00:00+00:00"
    }
  ],
  latest_case_risk: {
    id: 1,
    investigation_id: 7,
    assessment_version: 1,
    methodology_version: "case-unified-v1.0",
    overall_score: 72.5,
    risk_category: "High",
    contributing_claims: [],
    correlations_summary: [],
    repeated_indicators: [],
    evidence_gaps: [],
    mitigating_factors: [],
    explanation: { verified_facts: [], ai_generated_hypotheses: [], recommendations: [] },
    assessed_at: "2026-12-29T10:00:00+00:00"
  },
  case_risk_history: []
};

describe("CaseIntelligenceWorkspace", () => {
  beforeEach(() => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.includes("/case-intelligence")) {
        return Promise.resolve(new Response(JSON.stringify(sampleOverview), { status: 200 }));
      }
      if (url.includes("/relationship-graph")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({ investigation_id: 7, elements: { nodes: [], edges: [] }, node_count: 0, edge_count: 0 }),
            { status: 200 }
          )
        );
      }
      if (url.includes("/correlations/run") && init?.method === "POST") {
        return Promise.resolve(
          new Response(JSON.stringify({ investigation_id: 7, newly_detected_count: 0, items: sampleOverview.correlations }), { status: 200 })
        );
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders case overview, related claims, correlations, and triggers correlation run", async () => {
    render(
      <MemoryRouter>
        <CaseIntelligenceWorkspace invId={7} />
      </MemoryRouter>
    );

    expect(await screen.findByText("CLM-C21-001")).toBeInTheDocument();
    expect(screen.getByText("72.5")).toBeInTheDocument();
    expect(screen.getByText("Provider #1 appears across 2 claims.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Run Cross-Claim Correlation" }));
    await waitFor(() => {
      expect(globalThis.fetch).toHaveBeenCalledWith(
        expect.stringContaining("/api/v1/investigations/7/correlations/run"),
        expect.objectContaining({ method: "POST" })
      );
    });
  });
});
