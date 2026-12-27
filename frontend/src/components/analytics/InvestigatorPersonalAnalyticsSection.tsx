import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Card, SectionHeader } from "../ui";
import { useAuth } from "../../context/AuthContext";
import { fetchInvestigatorPersonalAnalytics } from "../../services/analyticsService";
import type { InvestigatorPersonalAnalyticsResponse } from "../../types/analytics";

export function InvestigatorPersonalAnalyticsSection() {
  const { token } = useAuth();
  const [data, setData] = useState<InvestigatorPersonalAnalyticsResponse | null>(null);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    fetchInvestigatorPersonalAnalytics(token, "30d")
      .then((res) => {
        if (!cancelled && res && typeof res.assigned_claims_count === "number") {
          setData(res);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [token]);

  if (!data) return null;

  return (
    <Card className="space-y-4">
      <SectionHeader
        title="Personal Investigation & Evidence Analytics"
        description="Strictly scoped to your assigned claims and investigations."
        actions={
          <Link
            to="/investigations"
            className="text-xs font-semibold text-horizon-600 hover:underline"
          >
            Open Investigations Queue →
          </Link>
        }
      />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
        <div className="rounded-lg bg-surface-muted p-3">
          <span className="text-ink-muted">Overdue Assigned</span>
          <p className="mt-1 font-display text-xl font-bold text-navy-900">
            {data.overdue_count}
          </p>
        </div>
        <div className="rounded-lg bg-surface-muted p-3">
          <span className="text-ink-muted">Pending Evidence Reviews</span>
          <p className="mt-1 font-display text-xl font-bold text-navy-900">
            {data.pending_evidence_reviews}
          </p>
        </div>
        <div className="rounded-lg bg-surface-muted p-3">
          <span className="text-ink-muted">Pending Document Fields</span>
          <p className="mt-1 font-display text-xl font-bold text-navy-900">
            {data.pending_document_field_reviews}
          </p>
        </div>
        <div className="rounded-lg bg-surface-muted p-3">
          <span className="text-ink-muted">High / Critical Assigned</span>
          <p className="mt-1 font-display text-xl font-bold text-navy-900">
            {(data.risk_distribution.High ?? 0) + (data.risk_distribution.Critical ?? 0)}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-secondary">
        <span>{data.integrity_disclaimer}</span>
        <Badge variant="neutral">Scope: {data.scope}</Badge>
      </div>
    </Card>
  );
}
