import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { UnifiedIntelligenceSection } from "./UnifiedIntelligenceSection";

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    token: "test-admin-token",
    user: { id: 1, full_name: "Admin User", email: "admin@truclaim.org", role: "admin" },
  }),
}));

describe("UnifiedIntelligenceSection", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    globalThis.ResizeObserver = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
  });

  it("renders executive KPIs, provider table, drill-down links, and integrity disclaimer", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/analytics/executive")) {
          return new Response(
            JSON.stringify({
              window: { range: "30d", start: "2026-11-27T00:00:00Z", end: "2026-12-27T00:00:00Z" },
              kpis: {
                total_claims_processed: 42,
                previous_period_claims: 30,
                claims_delta_pct: 40,
                total_billed_amount: 850000,
                claims_under_investigation: 5,
                high_critical_risk_claims: 7,
                investigation_completion_rate: 60,
                overdue_investigations: 2,
                pending_document_fields: 11,
              },
              risk_intelligence: {
                category_breakdown: { Low: 20, Medium: 15, High: 5, Critical: 2 },
                signals_by_engine: { rule: 12, ml: 0, anomaly: 4, graph: 3 },
                claim_trends: [],
              },
              investigation_intelligence: {
                total_investigations: 10,
                status_distribution: { in_progress: 4, closed: 6 },
                completion_rate: 60,
                overdue_count: 2,
                evidence_status_distribution: {},
                finding_status_distribution: {},
              },
              document_intelligence: {
                processing_status_distribution: {},
                document_type_distribution: {},
                pending_field_verifications: 11,
                inconsistencies_by_category: {},
              },
              network_intelligence: {
                has_run: true,
                run_key: "GPH-1",
                node_count: 14,
                edge_count: 18,
                component_count: 3,
                finding_count: 2,
                severity_breakdown: {},
              },
              hospital_patterns: [],
              integrity_disclaimer: "CMS DE-SynPUF contains no verified fraud labels.",
            }),
            { status: 200 }
          );
        }
        return new Response(
          JSON.stringify({
            items: [
              {
                provider_id: 9,
                provider_code: "PRV-9",
                full_name: "Dr. Analytics Hub",
                specialty: "Cardiology",
                risk_tier: "Medium",
                claim_count: 12,
                distinct_patients: 8,
                total_billed: 240000,
                avg_billed: 20000,
                high_value_claims: 4,
              },
            ],
            pagination: { page: 1, per_page: 8, total: 1, pages: 1 },
            integrity_disclaimer: "CMS DE-SynPUF contains no verified fraud labels.",
          }),
          { status: 200 }
        );
      })
    );

    render(
      <MemoryRouter>
        <UnifiedIntelligenceSection />
      </MemoryRouter>
    );

    expect(await screen.findByText("Unified Fraud Intelligence Analytics")).toBeInTheDocument();
    expect(await screen.findByText("42")).toBeInTheDocument();
    expect(await screen.findByText("Dr. Analytics Hub (PRV-9)")).toBeInTheDocument();
    expect(
      await screen.findByText("CMS DE-SynPUF contains no verified fraud labels.")
    ).toBeInTheDocument();
  });
});
