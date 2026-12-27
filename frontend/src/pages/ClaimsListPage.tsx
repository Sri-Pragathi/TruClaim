import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Permission } from "../auth/permissions";
import { ClaimFormModal } from "../components/claims/ClaimFormModal";
import { PageTransition } from "../components/motion";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  PageHeader,
  Select,
  Skeleton
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../services/api";
import {
  createClaim,
  fetchClaims,
  fetchClaimsMetadata
} from "../services/claimsService";
import type {
  ClaimsMetadataResponse,
  ClaimsPagination,
  ClaimSummary,
  RiskCategory
} from "../types/claims";

function riskBadgeVariant(category: RiskCategory | null) {
  switch (category) {
    case "Low":
      return "success" as const;
    case "Medium":
      return "warning" as const;
    case "High":
      return "high" as const;
    case "Critical":
      return "danger" as const;
    default:
      return "neutral" as const;
  }
}

export function ClaimsListPage() {
  const { token, hasPermission, role } = useAuth();

  const [claims, setClaims] = useState<ClaimSummary[]>([]);
  const [pagination, setPagination] = useState<ClaimsPagination>({
    page: 1,
    per_page: 10,
    total: 0,
    total_pages: 0
  });
  const [metadata, setMetadata] = useState<ClaimsMetadataResponse | null>(null);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [hospitalFilter, setHospitalFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sortBy, setSortBy] = useState("updated_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);

  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [createOpen, setCreateOpen] = useState(false);

  const loadClaims = useCallback(async () => {
    if (!token) return;
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const res = await fetchClaims(token, {
        search,
        status: statusFilter,
        risk_category: riskFilter,
        hospital_id: hospitalFilter,
        date_from: dateFrom ? `${dateFrom}T00:00:00Z` : "",
        date_to: dateTo ? `${dateTo}T23:59:59Z` : "",
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        per_page: 10
      });
      setClaims(res.claims);
      setPagination(res.pagination);
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError ? err.message : "Unable to load claims."
      );
    } finally {
      setIsLoading(false);
    }
  }, [
    token,
    search,
    statusFilter,
    riskFilter,
    hospitalFilter,
    dateFrom,
    dateTo,
    sortBy,
    sortDir,
    page
  ]);

  useEffect(() => {
    void loadClaims();
  }, [loadClaims]);

  useEffect(() => {
    if (!token) return;
    void fetchClaimsMetadata(token)
      .then(setMetadata)
      .catch(() => {});
  }, [token]);

  const handleCreateClaim = async (payload: Record<string, unknown>) => {
    if (!token) return;
    await createClaim(token, payload);
    setPage(1);
    await loadClaims();
  };

  const canCreate = hasPermission(Permission.CLAIMS_CREATE);

  return (
    <PageTransition className="space-y-6">
      <PageHeader
        eyebrow="Hospitalization Claims"
        title="Claims Management"
        subtitle={
          role === "admin"
            ? "Search, filter, create, and manage hospitalization insurance claims."
            : "View and update hospitalization claims assigned to your investigator queue."
        }
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <Link to={role === "admin" ? "/admin" : "/investigator"}>
              <Button variant="secondary" size="md">
                Back to Dashboard
              </Button>
            </Link>
            {canCreate && (
              <Button
                variant="gold"
                size="md"
                onClick={() => setCreateOpen(true)}
              >
                New Claim
              </Button>
            )}
          </div>
        }
      />

      {/* Search & Filter Controls */}
      <Card className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Input
            label="Search Claim #"
            placeholder="e.g. CLM-2026-"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
          <Select
            label="Status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: "", label: "All Statuses" },
              ...(metadata?.statuses ?? [
                "submitted",
                "under_review",
                "flagged",
                "escalated",
                "approved",
                "rejected",
                "closed"
              ]).map((s) => ({ value: s, label: s }))
            ]}
          />
          <Select
            label="Risk Category"
            value={riskFilter}
            onChange={(e) => {
              setRiskFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: "", label: "All Risk Tiers" },
              { value: "Low", label: "Low" },
              { value: "Medium", label: "Medium" },
              { value: "High", label: "High" },
              { value: "Critical", label: "Critical" }
            ]}
          />
          <Select
            label="Hospital"
            value={hospitalFilter}
            onChange={(e) => {
              setHospitalFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: "", label: "All Hospitals" },
              ...(metadata?.hospitals ?? []).map((h) => ({
                value: String(h.id),
                label: h.name
              }))
            ]}
          />
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Input
            label="Admission From"
            type="date"
            value={dateFrom}
            onChange={(e) => {
              setDateFrom(e.target.value);
              setPage(1);
            }}
          />
          <Input
            label="Admission To"
            type="date"
            value={dateTo}
            onChange={(e) => {
              setDateTo(e.target.value);
              setPage(1);
            }}
          />
          <Select
            label="Sort By"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            options={[
              { value: "updated_at", label: "Last Updated" },
              { value: "admission_date", label: "Admission Date" },
              { value: "total_billed_amount", label: "Billed Amount" },
              { value: "claim_number", label: "Claim Reference" }
            ]}
          />
          <Select
            label="Direction"
            value={sortDir}
            onChange={(e) => setSortDir(e.target.value as "asc" | "desc")}
            options={[
              { value: "desc", label: "Descending" },
              { value: "asc", label: "Ascending" }
            ]}
          />
        </div>
      </Card>

      {errorMessage && (
        <div
          role="alert"
          className="rounded-xl border border-status-danger-border bg-status-danger-bg p-4 flex flex-wrap items-center justify-between gap-3"
        >
          <p className="text-sm font-medium text-status-danger">{errorMessage}</p>
          <Button size="sm" variant="danger" onClick={() => void loadClaims()}>
            Retry
          </Button>
        </div>
      )}

      {/* Claims Table */}
      <Card className="space-y-4">
        {isLoading ? (
          <div className="space-y-3">
            <Skeleton variant="text" className="w-1/3" />
            <Skeleton variant="rect" />
            <Skeleton variant="rect" />
          </div>
        ) : claims.length === 0 ? (
          <EmptyState
            title="No Hospitalization Claims Found"
            description="No claims match your current filters, or no claims have been ingested yet."
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-line-subtle text-xs uppercase text-ink-muted">
                  <tr>
                    <th className="py-2.5 pr-4">Claim #</th>
                    <th className="py-2.5 pr-4">Patient Ref</th>
                    <th className="py-2.5 pr-4">Hospital</th>
                    <th className="py-2.5 pr-4">Stay Dates</th>
                    <th className="py-2.5 pr-4">Billed</th>
                    <th className="py-2.5 pr-4">Status</th>
                    <th className="py-2.5 pr-4">Risk</th>
                    <th className="py-2.5 pr-4">Investigator</th>
                    <th className="py-2.5 text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line-subtle">
                  {claims.map((claim) => (
                    <tr key={claim.id}>
                      <td className="py-3 pr-4 font-semibold text-navy-900">
                        {claim.claim_number}
                      </td>
                      <td className="py-3 pr-4 text-ink-secondary">
                        {claim.patient_ref ?? "—"}
                      </td>
                      <td className="py-3 pr-4 text-ink-secondary">
                        {claim.hospital?.name ?? "—"}
                      </td>
                      <td className="py-3 pr-4 text-xs text-ink-secondary">
                        {claim.admission_date?.slice(0, 10) ?? "—"} →{" "}
                        {claim.discharge_date?.slice(0, 10) ?? "—"}
                      </td>
                      <td className="py-3 pr-4 font-medium text-navy-900">
                        ${Number(claim.total_billed_amount).toLocaleString("en-US", {
                          minimumFractionDigits: 2,
                          maximumFractionDigits: 2
                        })}
                      </td>
                      <td className="py-3 pr-4">
                        <Badge variant="blue">{claim.status}</Badge>
                      </td>
                      <td className="py-3 pr-4">
                        <Badge variant={riskBadgeVariant(claim.risk_category)}>
                          {claim.risk_category ?? "Unassessed"}
                        </Badge>
                      </td>
                      <td className="py-3 pr-4 text-xs text-ink-secondary">
                        {claim.assigned_investigator?.full_name ?? "Unassigned"}
                      </td>
                      <td className="py-3 text-right">
                        <Link to={`/claims/${claim.id}`}>
                          <Button size="sm" variant="secondary">
                            View
                          </Button>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line-subtle pt-4 text-xs text-ink-secondary">
              <span>
                Page {pagination.page} of {Math.max(1, pagination.total_pages)} ({pagination.total} total claims)
              </span>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={pagination.page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={pagination.page >= pagination.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>

      <ClaimFormModal
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        metadata={metadata}
        onSubmit={handleCreateClaim}
      />
    </PageTransition>
  );
}
