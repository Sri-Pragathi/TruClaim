import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LoadingSpinner,
  PageHeader,
  Select,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { fetchInvestigations } from "../services/investigationService";
import type { InvestigationSummary } from "../types/investigation";

function priorityVariant(
  priority: string
): "neutral" | "success" | "warning" | "danger" | "gold" {
  switch (priority) {
    case "critical":
    case "high":
      return "danger";
    case "medium":
      return "warning";
    case "low":
      return "success";
    default:
      return "neutral";
  }
}

export function InvestigationsListPage() {
  const { token } = useAuth();
  const [items, setItems] = useState<InvestigationSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetchInvestigations(token, {
        status: statusFilter || undefined,
        priority: priorityFilter || undefined,
        overdue_only: overdueOnly,
        search: search || undefined,
      });
      setItems(res.items ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load investigations.");
    } finally {
      setLoading(false);
    }
  }, [token, statusFilter, priorityFilter, overdueOnly, search]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Investigations Queue"
        subtitle="Manage assigned hospitalization investigations, evidence verification, findings, and reports."
      />

      <Card>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
          <Input
            label="Search Claim Number"
            placeholder="e.g. CLM-2026"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <Select
            label="Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            options={[
              { value: "", label: "All Statuses" },
              { value: "open", label: "Open" },
              { value: "assigned", label: "Assigned" },
              { value: "in_progress", label: "In Progress" },
              { value: "pending_evidence", label: "Pending Evidence" },
              { value: "under_review", label: "Under Review" },
              { value: "completed", label: "Completed" },
              { value: "closed", label: "Closed" },
            ]}
          />
          <Select
            label="Priority"
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            options={[
              { value: "", label: "All Priorities" },
              { value: "low", label: "Low" },
              { value: "medium", label: "Medium" },
              { value: "high", label: "High" },
              { value: "critical", label: "Critical" },
            ]}
          />
          <div className="flex items-end gap-2">
            <Button
              type="button"
              variant={overdueOnly ? "primary" : "secondary"}
              onClick={() => setOverdueOnly((v) => !v)}
            >
              {overdueOnly ? "Showing Overdue" : "Overdue Only"}
            </Button>
          </div>
        </div>
      </Card>

      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <Card className="flex justify-center py-14">
          <LoadingSpinner label="Loading investigations..." />
        </Card>
      ) : items.length === 0 ? (
        <EmptyState
          title="No Investigations Found"
          description="No authorized investigations match your current filters."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {items.map((inv) => (
            <Card key={inv.id} className="flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-display text-base font-semibold text-navy-900">
                    Investigation #{inv.id} — {inv.claim_number ?? `Claim #${inv.claim_id}`}
                  </span>
                  <Badge variant="gold">{inv.status}</Badge>
                  <Badge variant={priorityVariant(inv.priority)}>{inv.priority}</Badge>
                  {inv.is_overdue && <Badge variant="danger">Overdue</Badge>}
                </div>
                <p className="text-xs text-ink-secondary">
                  Investigator: {inv.assigned_investigator?.full_name ?? "Unassigned"} · Due:{" "}
                  {inv.due_date ? inv.due_date.slice(0, 10) : "No due date"}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Link to={`/investigations/${inv.id}`}>
                  <Button type="button" size="sm" variant="primary">
                    Open Workspace
                  </Button>
                </Link>
                <Link to={`/claims/${inv.claim_id}`}>
                  <Button type="button" size="sm" variant="secondary">
                    View Claim
                  </Button>
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
