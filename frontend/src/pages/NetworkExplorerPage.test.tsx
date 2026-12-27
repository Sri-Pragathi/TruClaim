import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { NetworkExplorerPage } from "./NetworkExplorerPage";

const mockUseAuth = vi.fn();

vi.mock("../context/AuthContext", () => ({
  useAuth: () => mockUseAuth(),
}));

describe("NetworkExplorerPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    mockUseAuth.mockReturnValue({
      token: "test-admin-token",
      user: { id: 1, full_name: "Admin User", email: "admin@truclaim.org", role: "admin" },
    });
  });

  it("renders overview, clusters, entity selection, findings highlight, and analysis trigger", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/graph/overview")) {
        return new Response(
          JSON.stringify({
            scope: "full",
            node_count: 6,
            edge_count: 7,
            component_count: 1,
            density: 0.4667,
            entity_counts: { patient: 2, provider: 1, hospital: 1, policy: 0, claim: 2 },
            finding_count: 1,
            risk_distribution: { Low: 0, Medium: 0, High: 1, Critical: 0 },
            latest_run: {
              id: 1,
              run_key: "GPH-TEST1",
              triggered_by_user_id: 1,
              status: "completed",
              scope: "full",
              node_count: 6,
              edge_count: 7,
              component_count: 1,
              finding_count: 1,
              graph_fingerprint: "abc",
              thresholds: {},
              summary: {},
              created_at: "2026-12-27T11:00:00Z",
            },
            algorithm_notes: ["Exact centrality computed."],
            limitations_note: "Investigative leads only; never proof of fraud.",
          }),
          { status: 200 }
        );
      }
      if (url.includes("/graph/networks?")) {
        return new Response(
          JSON.stringify({
            items: [
              {
                cluster_id: "COMP-1",
                node_count: 6,
                edge_count: 7,
                density: 0.4667,
                claim_count: 2,
                provider_count: 1,
                patient_count: 2,
                highest_risk: "High",
                finding_count: 1,
                claim_ids: [101, 102],
              },
            ],
            pagination: { page: 1, per_page: 25, total: 1, pages: 1 },
            limitations_note: "Investigative leads only.",
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/graph/networks/COMP-1")) {
        return new Response(
          JSON.stringify({
            cluster: {
              cluster_id: "COMP-1",
              node_count: 6,
              edge_count: 7,
              density: 0.4667,
              claim_count: 2,
              provider_count: 1,
              patient_count: 2,
              highest_risk: "High",
              finding_count: 1,
              claim_ids: [101, 102],
              node_ids: ["provider:5", "claim:101"],
            },
            elements: {
              nodes: [
                {
                  data: {
                    id: "provider:5",
                    entity_type: "provider",
                    entity_id: 5,
                    label: "Dr. Network Hub",
                    risk_category: "High",
                    degree_centrality: 0.8,
                    betweenness_centrality: 0.45,
                    metadata: { provider_code: "PRV-5" },
                  },
                },
                {
                  data: {
                    id: "claim:101",
                    entity_type: "claim",
                    entity_id: 101,
                    label: "CLM-101",
                    risk_category: "High",
                    degree_centrality: 0.5,
                    betweenness_centrality: 0.1,
                    metadata: { claim_number: "CLM-101" },
                  },
                },
              ],
              edges: [
                {
                  data: {
                    id: "e1",
                    source: "claim:101",
                    target: "provider:5",
                    relationship_type: "CLAIM_BILLED_PROVIDER",
                    provenance_table: "claim_provider_links",
                    provenance_id: "11",
                    claim_id: 101,
                  },
                },
              ],
            },
            findings: [],
            limitations_note: "Investigative leads only.",
          }),
          { status: 200 }
        );
      }
      if (url.includes("/graph/findings")) {
        return new Response(
          JSON.stringify({
            run: null,
            items: [
              {
                id: 1,
                finding_uid: "GNF-1001",
                analysis_run_id: 1,
                pattern_type: "shared_provider_concentration",
                title: "Concentrated Billing Network around Dr. Network Hub",
                risk_category: "High",
                network_score: 72,
                cluster_id: "COMP-1",
                involved_entities: [
                  {
                    node_id: "provider:5",
                    entity_type: "provider",
                    entity_id: 5,
                    label: "Dr. Network Hub",
                    role: "hub_provider",
                  },
                ],
                related_claim_ids: [101],
                supporting_evidence: [],
                observed_value: 4,
                threshold_value: 3,
                explanation: "Provider linked to multiple claims.",
                finding_fingerprint: "fp1",
                created_at: "2026-12-27T11:00:00Z",
                limitations_note: "Investigative leads only.",
              },
            ],
            pagination: { page: 1, per_page: 25, total: 1, pages: 1 },
            limitations_note: "Investigative leads only.",
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/graph/analyze") && init?.method === "POST") {
        return new Response(
          JSON.stringify({
            deduplicated: false,
            run: {
              id: 2,
              run_key: "GPH-TEST2",
              node_count: 6,
              edge_count: 7,
              component_count: 1,
              finding_count: 1,
            },
            findings: [],
            limitations_note: "Investigative leads only.",
          }),
          { status: 201 }
        );
      }
      return new Response("{}", { status: 404 });
    });

    vi.stubGlobal("fetch", fetchMock);

    render(
      <MemoryRouter>
        <NetworkExplorerPage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Fraud Network Explorer")).toBeInTheDocument();
    expect(await screen.findByText("COMP-1")).toBeInTheDocument();
    expect(
      await screen.findByText("Concentrated Billing Network around Dr. Network Hub")
    ).toBeInTheDocument();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "claim: CLM-101" }));
    await waitFor(() => {
      expect(screen.getByText("Open Claim Details →")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "Highlight Cluster" }));
    expect(screen.getByRole("button", { name: "Clear Highlight" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Run Network Analysis" }));
    expect(await screen.findByText(/Completed NetworkX analysis GPH-TEST2/i)).toBeInTheDocument();
  });
});
