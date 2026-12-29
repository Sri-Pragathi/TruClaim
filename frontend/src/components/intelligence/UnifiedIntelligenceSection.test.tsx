import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UnifiedIntelligenceSection } from "./UnifiedIntelligenceSection";

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    token: "mock-jwt-token",
    isAuthenticated: true,
    user: { id: 1, full_name: "Test Investigator", email: "inv@truclaim.test", role: "investigator" },
    hasRole: () => true,
    logout: vi.fn()
  })
}));

const sampleAssessment = {
  id: 10,
  claim_id: 5,
  assessment_version: 1,
  config_version: 1,
  overall_score: 76.5,
  risk_category: "Critical",
  confidence_score: 0.72,
  methodology_version: "unified-v1.0",
  engine_contributions: [
    {
      engine: "rules",
      label: "Rule-Based FWA Detection",
      status: "available",
      raw_score: 80,
      weight: 0.3,
      weighted_contribution: 24,
      version: "assessment#1",
      signal_count: 1
    },
    {
      engine: "graph",
      label: "Graph Fraud Network Analysis",
      status: "missing",
      raw_score: null,
      weight: 0.18,
      weighted_contribution: null,
      version: "graph-unrun",
      signal_count: 0
    }
  ],
  ranked_factors: [
    {
      rank: 1,
      factor_id: "rule:BILL-001:1",
      factor_name: "High Billed Amount",
      severity: "Critical",
      contributing_engine: "rules",
      corroborated_by: ["ml_anomaly"],
      evidence_refs: [{ source_type: "detection_signal", record_id: 1 }],
      contribution: 38.5,
      explanation: "Total billed amount exceeds inpatient benchmark.",
      verification_action: "Verify itemized hospital bill."
    }
  ],
  evidence_refs: [{ source_type: "detection_signal", record_id: 1 }],
  missing_evidence: ["NetworkX graph analysis has not been run."],
  mitigating_factors: [],
  explanation: {
    explanation_source: "deterministic",
    verified_facts: [
      { statement: "Claim CLM-0005 scored 76.50/100 (Critical risk).", citations: [] }
    ],
    ai_generated_hypotheses: [
      {
        hypothesis: "Potential billing anomaly requiring human review.",
        uncertainty: "Signals are not confirmed fraud."
      }
    ],
    recommendations: [
      { action: "Verify itemized hospital bill.", addresses: "High Billed Amount" }
    ],
    limitations: ["Engine coverage confidence is 72%."],
    integrity_notice: "Advisory intelligence only."
  },
  engine_failures: [],
  assessed_by_id: 1,
  assessed_at: "2026-12-29T10:00:00+00:00"
};

describe("UnifiedIntelligenceSection", () => {
  beforeEach(() => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.includes("/intelligence/assess") && init?.method === "POST") {
        return Promise.resolve(
          new Response(JSON.stringify({ ...sampleAssessment, assessment_version: 2 }), {
            status: 201
          })
        );
      }
      if (url.includes("/intelligence/latest")) {
        return Promise.resolve(
          new Response(JSON.stringify({ assessment: sampleAssessment }), { status: 200 })
        );
      }
      if (url.includes("/intelligence/history")) {
        return Promise.resolve(
          new Response(JSON.stringify({ items: [sampleAssessment] }), { status: 200 })
        );
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders unified risk score, ranked factors, and explanation sections", async () => {
    render(
      <MemoryRouter>
        <UnifiedIntelligenceSection claimId={5} investigationId={2} />
      </MemoryRouter>
    );

    expect(await screen.findByText("76.5")).toBeInTheDocument();
    expect(screen.getByText("High Billed Amount")).toBeInTheDocument();
    expect(screen.getByText(/Claim CLM-0005 scored 76.50\/100/i)).toBeInTheDocument();
    expect(screen.getByText(/Potential billing anomaly requiring human review/i)).toBeInTheDocument();
    expect(screen.getByText("Open Investigation #2")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Run Unified Assessment" }));
    await waitFor(() => {
      expect(globalThis.fetch).toHaveBeenCalledWith(
        expect.stringContaining("/api/v1/claims/5/intelligence/assess"),
        expect.objectContaining({ method: "POST" })
      );
    });
  });
});
