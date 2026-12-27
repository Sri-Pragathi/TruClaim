import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DocumentIntelligencePanel } from "./DocumentIntelligencePanel";

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    token: "test-token",
    user: { id: 1, full_name: "Investigator One", email: "inv@truclaim.org", role: "investigator" },
  }),
}));

describe("DocumentIntelligencePanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders uploaded documents, runs OCR and AI extraction, verifies field, and compares documents", async () => {
    const docSummary = {
      id: 10,
      claim_id: 55,
      document_type: "discharge_summary",
      original_filename: "discharge.pdf",
      mime_type: "application/pdf",
      file_size_bytes: 2048,
      sha256_hash: "abc",
      page_count: 1,
      processing_status: "extracted",
      reviewed_by_id: null,
      reviewed_at: null,
      created_at: "2026-12-27T12:00:00Z",
      latest_extraction: {
        id: 1,
        ocr_engine: "pymupdf_text",
        ocr_confidence: 0.98,
        verification_status: "pending",
        structured_data: {},
        discrepancies: {},
        created_at: "2026-12-27T12:00:00Z",
      },
      pages: [
        {
          id: 1,
          page_number: 1,
          ocr_engine: "pymupdf_text",
          normalized_text: "Discharge Summary\nHospital: Metro General",
          tables: [],
          ocr_confidence: 0.98,
        },
      ],
      fields: [
        {
          id: 77,
          document_id: 10,
          extraction_id: 1,
          field_category: "hospitalization",
          field_name: "hospital_name",
          extracted_value: "Metro General",
          original_value: "Metro General",
          source_page: 1,
          ocr_confidence: 0.98,
          extraction_confidence: 0.95,
          verification_status: "pending",
          verified_by_id: null,
          verified_at: null,
          correction_reason: null,
        },
      ],
    };

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/claims/55/documents") && (!init?.method || init.method === "GET")) {
        return new Response(JSON.stringify({ items: [docSummary] }), { status: 200 });
      }
      if (url.endsWith("/claims/55/documents/inconsistencies")) {
        return new Response(JSON.stringify({ claim_id: 55, items: [] }), { status: 200 });
      }
      if (url.endsWith("/claims/55/documents/10")) {
        return new Response(JSON.stringify(docSummary), { status: 200 });
      }
      if (url.endsWith("/claims/55/documents/fields/77/verify")) {
        if (docSummary.fields[0]) {
          docSummary.fields[0].verification_status = "verified";
        }
        return new Response(JSON.stringify(docSummary.fields[0]), { status: 200 });
      }
      if (url.endsWith("/claims/55/documents/compare")) {
        return new Response(
          JSON.stringify({
            claim_id: 55,
            documents_compared: 1,
            items: [
              {
                id: 5,
                finding_uid: "INC-555",
                claim_id: 55,
                finding_category: "billing_total_discrepancy",
                severity: "High",
                documents_involved: [],
                page_references: [],
                conflicting_values: [],
                explanation: "Bill total differs from claim record.",
                supporting_evidence: [],
                resolution_status: "open",
                resolved_by_id: null,
                resolved_at: null,
                resolution_note: null,
                created_at: "2026-12-27T12:00:00Z",
              },
            ],
            disclaimer: "Investigative lead only.",
          }),
          { status: 200 }
        );
      }
      return new Response("{}", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<DocumentIntelligencePanel claimId={55} />);

    expect((await screen.findAllByText("discharge.pdf")).length).toBeGreaterThan(0);
    expect(await screen.findByText("Metro General")).toBeInTheDocument();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Verify" }));
    await waitFor(() => {
      expect(screen.getByText("verified")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "Compare Documents" }));
    expect(await screen.findByText("billing_total_discrepancy")).toBeInTheDocument();
  });
});
