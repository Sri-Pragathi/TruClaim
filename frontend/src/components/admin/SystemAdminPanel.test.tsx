import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SystemAdminPanel } from "./SystemAdminPanel";

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    token: "test-admin-token",
    user: { id: 1, full_name: "Admin User", email: "admin@truclaim.org", role: "admin" },
  }),
}));

describe("SystemAdminPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders subsystem health, rules with confirmation modal, ML registry, and audit tabs", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/admin/system-health")) {
          return new Response(
            JSON.stringify({
              checked_at: "2026-12-27T15:20:00Z",
              services: [
                {
                  name: "Database (SQLAlchemy)",
                  status: "Healthy",
                  verified: true,
                  detail: "SELECT 1 succeeded.",
                },
              ],
              warnings: [],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/admin/rules")) {
          return new Response(
            JSON.stringify({
              items: [
                {
                  rule_id: "RULE-BILL-001",
                  name: "High Billed Amount",
                  description: "Flags high inpatient amounts.",
                  category: "billing",
                  severity: "High",
                  version: "1.0.0",
                  enabled: true,
                  thresholds: { max_amount: 50000 },
                  config_version: 1,
                  history_count: 0,
                },
              ],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/admin/ml-models")) {
          return new Response(JSON.stringify({ items: [] }), { status: 200 });
        }
        if (url.includes("/admin/audit-intelligence")) {
          return new Response(
            JSON.stringify({
              items: [
                {
                  id: 1,
                  actor_id: 1,
                  actor_role: "admin",
                  action: "admin.rule_updated",
                  resource_type: "rule_configuration",
                  resource_id: "RULE-BILL-001",
                  details: null,
                  ip_address: "127.0.0.1",
                  created_at: "2026-12-27T15:20:00Z",
                },
              ],
              pagination: { page: 1, per_page: 25, total: 1, pages: 1 },
            }),
            { status: 200 }
          );
        }
        if (url.includes("/admin/settings")) {
          return new Response(JSON.stringify({ items: [] }), { status: 200 });
        }
        return new Response("{}", { status: 404 });
      })
    );

    render(<SystemAdminPanel />);

    expect(await screen.findByText("Database (SQLAlchemy)")).toBeInTheDocument();
    expect(screen.getByText("Healthy")).toBeInTheDocument();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Rule Engine" }));
    expect(await screen.findByText(/RULE-BILL-001/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Disable" }));
    expect(await screen.findByText(/Disable Rule RULE-BILL-001/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cancel" }));

    await user.click(screen.getByRole("button", { name: "Audit Intelligence" }));
    expect(await screen.findByText("admin.rule_updated")).toBeInTheDocument();
  });
});
