import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ReportingCentrePage } from "./ReportingCentrePage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    token: "test-admin-token",
    user: { id: 1, full_name: "Admin User", email: "admin@truclaim.org", role: "admin" },
  }),
}));

describe("ReportingCentrePage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders categories, previews report, generates export, and displays history", async () => {
    const historyItems: Array<Record<string, unknown>> = [];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.endsWith("/reports/categories")) {
          return new Response(
            JSON.stringify({
              categories: [
                { id: "claim_reports", title: "Claim Reports", admin_only: false },
                { id: "executive_analytics", title: "Executive Analytics Reports", admin_only: true },
              ],
              formats: ["pdf", "csv", "xlsx"],
            }),
            { status: 200 }
          );
        }
        if (url.endsWith("/reports/history")) {
          return new Response(JSON.stringify({ items: historyItems }), { status: 200 });
        }
        if (url.endsWith("/reports/templates")) {
          return new Response(JSON.stringify({ items: [] }), { status: 200 });
        }
        if (url.endsWith("/reports/preview")) {
          return new Response(
            JSON.stringify({
              title: "TruClaim — Claim Reports",
              category: "claim_reports",
              generated_at: "2026-12-27T15:00:00Z",
              generated_by: "Admin User",
              filters: {},
              summary_metrics: { "Claims Included": 1 },
              narrative_sections: [],
              columns: ["Claim Number", "Status"],
              rows: [["CLM-1", "flagged"]],
              integrity_notice: "Generated strictly from authorized records.",
            }),
            { status: 200 }
          );
        }
        if (url.endsWith("/reports/generate") && init?.method === "POST") {
          const rec = {
            id: 1,
            report_uid: "RPT-1001",
            category: "claim_reports",
            title: "TruClaim — Claim Reports",
            output_format: "pdf",
            status: "completed",
            filters: {},
            row_count: 1,
            file_size_bytes: 1200,
            sha256_hash: "abc",
            error_message: null,
            generated_by_id: 1,
            generated_by_name: "Admin User",
            expires_at: "2027-01-03T15:00:00Z",
            created_at: "2026-12-27T15:00:00Z",
          };
          historyItems.push(rec);
          return new Response(JSON.stringify(rec), { status: 201 });
        }
        return new Response("{}", { status: 404 });
      })
    );

    render(
      <MemoryRouter>
        <ReportingCentrePage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Reporting & Export Centre")).toBeInTheDocument();
    expect(await screen.findByText("Executive Analytics Reports")).toBeInTheDocument();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Preview Report" }));
    expect(await screen.findByText("CLM-1")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Generate & Export" }));
    expect(await screen.findByText(/Generated RPT-1001/i)).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Download" })).toBeInTheDocument();
  });
});
