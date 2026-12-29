import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PredictiveIntelligencePanel } from "./PredictiveIntelligencePanel";

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    token: "mock-jwt-token",
    isAuthenticated: true,
    user: { id: 1, full_name: "Admin User", email: "admin@truclaim.test", role: "admin" },
    hasRole: () => true,
    logout: vi.fn()
  })
}));

const samplePredictive = {
  range: "all",
  integrity_notice: "Statistical indicators only, not calibrated fraud probabilities.",
  coverage: { total_claims: 4, assessed_claims: 3, coverage_percentage: 75 },
  trends: [{ month: "2026-04", claim_count: 4, total_billed: 120000, high_risk_count: 2, avg_anomaly_score: 64 }],
  provider_profiles: [
    {
      provider_id: 1,
      provider_code: "P1",
      full_name: "Dr. Crest",
      specialty: "Surgery",
      claim_count: 4,
      avg_billed_amount: 30000,
      avg_los_days: 5,
      high_risk_count: 2,
      top_diagnoses: ["J18.9"],
      limitation_note: "Small sample size (< 5 claims)"
    }
  ],
  hospital_profiles: [],
  emerging_patterns: [
    {
      id: 9,
      pattern_uid: "PAT-1",
      pattern_category: "repeated_billing_combination",
      title: "Recurring Diagnosis Cluster: J18.9",
      methodology: "Diagnosis grouping",
      observation_period: "all",
      frequency: 4,
      severity: "High",
      trend: "emerging",
      supporting_claim_ids: [1, 2],
      explanation: "4 claims share primary diagnosis J18.9.",
      verification_status: "unverified"
    }
  ],
  prioritized_queue: [
    {
      claim_id: 1,
      claim_number: "CLM-P22-001",
      investigation_id: 3,
      investigation_status: "in_progress",
      risk_category: "Critical",
      priority_score: 84,
      priority_category: "Critical",
      contributing_factors: ["Risk score 78.0/100"],
      explanation: "Risk score 78.0/100",
      suggested_next_action: "Review top ranked risk factors"
    }
  ],
  model_governance: {
    models: [],
    drift_indicators: { status: "insufficient_data", sample_size: 2, mean_shift: null, warning: "Insufficient samples" },
    governance_notice: "Admin review required."
  }
};

describe("PredictiveIntelligencePanel", () => {
  beforeEach(() => {
    globalThis.ResizeObserver = class ResizeObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.includes("/api/v1/predictive/dashboard")) {
        return Promise.resolve(new Response(JSON.stringify(samplePredictive), { status: 200 }));
      }
      if (url.includes("/patterns/discover") && init?.method === "POST") {
        return Promise.resolve(
          new Response(JSON.stringify({ newly_discovered_count: 0, items: samplePredictive.emerging_patterns }), { status: 200 })
        );
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders predictive coverage, priority queue, emerging patterns, and triggers discovery", async () => {
    render(
      <MemoryRouter>
        <PredictiveIntelligencePanel />
      </MemoryRouter>
    );

    expect(await screen.findByText("CLM-P22-001")).toBeInTheDocument();
    expect(screen.getByText("Recurring Diagnosis Cluster: J18.9")).toBeInTheDocument();
    expect(screen.getByText(/Dr\. Crest/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Discover Patterns" }));
    await waitFor(() => {
      expect(globalThis.fetch).toHaveBeenCalledWith(
        expect.stringContaining("/api/v1/predictive/patterns/discover"),
        expect.objectContaining({ method: "POST" })
      );
    });
  });
});
