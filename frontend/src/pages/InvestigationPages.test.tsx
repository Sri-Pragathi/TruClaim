import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { InvestigationDetailPage } from "./InvestigationDetailPage";
import { InvestigationsListPage } from "./InvestigationsListPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    token: "test-token",
    user: { id: 1, full_name: "Admin User", email: "admin@truclaim.org", role: "admin" },
  }),
}));

describe("InvestigationsListPage & InvestigationDetailPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders InvestigationsListPage with overdue badge and links", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            items: [
              {
                id: 7,
                claim_id: 55,
                claim_number: "CLM-INV-77",
                claim_status: "flagged",
                total_billed_amount: 31200,
                assigned_investigator_id: 2,
                assigned_investigator: { id: 2, full_name: "Inv One", email: "inv@truclaim.org" },
                status: "in_progress",
                priority: "high",
                escalated_to_admin: false,
                due_date: "2026-12-20T00:00:00Z",
                is_overdue: true,
                completion_summary: null,
                opened_at: "2026-12-15T00:00:00Z",
                closed_at: null,
                updated_at: "2026-12-26T00:00:00Z",
              },
            ],
            pagination: { page: 1, per_page: 20, total: 1, pages: 1 },
          }),
          { status: 200 }
        )
      )
    );

    render(
      <MemoryRouter>
        <InvestigationsListPage />
      </MemoryRouter>
    );

    expect(await screen.findByText(/Investigation #7 — CLM-INV-77/i)).toBeInTheDocument();
    expect(screen.getByText("Overdue")).toBeInTheDocument();
  });

  it("renders InvestigationDetailPage workspace with evidence, findings, notes, and activities", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            investigation: {
              id: 7,
              claim_id: 55,
              claim_number: "CLM-INV-77",
              claim_status: "flagged",
              total_billed_amount: 31200,
              assigned_investigator_id: 2,
              assigned_investigator: { id: 2, full_name: "Inv One", email: "inv@truclaim.org" },
              status: "in_progress",
              priority: "high",
              escalated_to_admin: false,
              due_date: null,
              is_overdue: false,
              completion_summary: null,
              opened_at: "2026-12-15T00:00:00Z",
              closed_at: null,
              updated_at: "2026-12-26T00:00:00Z",
            },
            assignments: [],
            evidence: [
              {
                id: 1,
                investigation_id: 7,
                document_id: null,
                recorded_by_id: 2,
                evidence_type: "billing",
                title: "Billing Extract",
                summary: "Verified billing total mismatch",
                source_reference: null,
                evidence_status: "collected",
                sha256_hash: null,
                mime_type: null,
                file_size_bytes: null,
                has_file: false,
                version: 1,
                parent_evidence_id: null,
                reviewed_by_id: null,
                reviewed_at: null,
                review_note: null,
                is_verified: false,
                created_at: "2026-12-26T00:00:00Z",
              },
            ],
            findings: [],
            notes: [],
            activities: [
              {
                id: 1,
                actor_id: 1,
                activity_type: "investigation_opened",
                description: "Investigation opened.",
                is_system_generated: false,
                metadata: {},
                created_at: "2026-12-26T00:00:00Z",
              },
            ],
          }),
          { status: 200 }
        )
      )
    );

    render(
      <MemoryRouter initialEntries={["/investigations/7"]}>
        <Routes>
          <Route path="/investigations/:invId" element={<InvestigationDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText(/Investigation #7 — CLM-INV-77/i)).toBeInTheDocument();
    expect(await screen.findByText(/Billing Extract \(v1\)/i)).toBeInTheDocument();
  });
});
