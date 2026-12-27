import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { FloatingCopilotAssistant } from "./FloatingCopilotAssistant";

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    token: "test-token",
    user: { id: 1, full_name: "Investigator One", email: "inv@truclaim.org", role: "investigator" },
  }),
}));

describe("FloatingCopilotAssistant", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("opens copilot, sends a question, renders 3-part response and citations, and generates summary", async () => {
    const structuredPayload = {
      summary_headline: "Claim CLM-9001 shows High risk.",
      verified_facts: [
        {
          statement: "Claim billed $62,000.00 over 3 days.",
          citations: [
            {
              source_type: "claim",
              source_id: "55",
              label: "Claim #55",
              section_anchor: "claim-overview",
            },
          ],
        },
      ],
      hypotheses: [
        {
          hypothesis: "High-cost implant billing may explain total.",
          rationale: "Above peer baseline.",
          uncertainty_note: "Itemized bill not yet uploaded.",
          alternative_explanations: ["Complex inpatient procedure"],
          citations: [],
        },
      ],
      recommendations: [
        {
          action: "Upload and verify itemized hospital bill.",
          addresses_gap: "Missing itemized bill",
          priority: "high",
          citations: [],
        },
      ],
      evidence_gaps: ["No itemized bill uploaded."],
      insufficient_evidence: false,
      integrity_notice: "The AI must never invent facts.",
    };

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/copilot/conversations") && (!init?.method || init.method === "GET")) {
        return new Response(JSON.stringify({ items: [] }), { status: 200 });
      }
      if (url.endsWith("/copilot/suggestions")) {
        return new Response(
          JSON.stringify({ claim_id: 55, questions: ["Why was this claim flagged?"] }),
          { status: 200 }
        );
      }
      if (url.endsWith("/copilot/conversations") && init?.method === "POST") {
        return new Response(
          JSON.stringify({
            id: 12,
            conversation_uid: "COP-TEST12",
            claim_id: 55,
            investigation_id: null,
            user_id: 1,
            title: "Copilot — CLM-9001",
            created_at: "2026-12-27T12:25:00Z",
            updated_at: "2026-12-27T12:25:00Z",
            messages: [],
          }),
          { status: 201 }
        );
      }
      if (url.endsWith("/copilot/conversations/12/messages")) {
        return new Response(
          JSON.stringify({
            conversation_id: 12,
            user_message: {
              id: 1,
              conversation_id: 12,
              role: "user",
              content: "Why was this claim flagged?",
              structured_response: null,
              citations_validated: true,
              model_name: null,
              created_at: "2026-12-27T12:25:01Z",
            },
            assistant_message: {
              id: 2,
              conversation_id: 12,
              role: "assistant",
              content: structuredPayload.summary_headline,
              structured_response: structuredPayload,
              citations_validated: true,
              model_name: "gemini-3.6-flash",
              created_at: "2026-12-27T12:25:02Z",
            },
          }),
          { status: 201 }
        );
      }
      if (url.endsWith("/copilot/summary")) {
        return new Response(
          JSON.stringify({
            claim_id: 55,
            claim_number: "CLM-9001",
            citations_validated: true,
            model_name: "gemini-3.6-flash",
            summary: structuredPayload,
          }),
          { status: 200 }
        );
      }
      return new Response("{}", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <MemoryRouter>
        <FloatingCopilotAssistant claimId={55} claimNumber="CLM-9001" />
      </MemoryRouter>
    );

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "AI Copilot" }));
    expect(await screen.findByRole("dialog", { name: "AI Investigation Copilot" })).toBeInTheDocument();

    await user.click(await screen.findByRole("button", { name: "Why was this claim flagged?" }));

    await waitFor(() => {
      expect(screen.getByText("Verified Facts")).toBeInTheDocument();
      expect(screen.getByText("AI-Generated Hypotheses")).toBeInTheDocument();
      expect(screen.getByText("Recommendations (Advisory Only)")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "[Claim #55]" })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "Summary" }));
    expect(await screen.findByText("Structured Investigation Summary")).toBeInTheDocument();
  });
});
