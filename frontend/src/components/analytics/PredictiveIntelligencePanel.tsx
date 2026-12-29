import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis
} from "recharts";
import { useAuth } from "../../context/AuthContext";
import {
  discoverEmergingPatterns,
  fetchPredictiveDashboard,
  fetchPredictiveNarrative,
  verifyEmergingPattern
} from "../../services/predictiveIntelligenceService";
import type {
  PredictiveDashboardResponse,
  PredictiveNarrativeResponse,
  PredictiveRiskCategory
} from "../../types/predictiveIntelligence";
import { Badge, Button, Card, EmptyState, LoadingSpinner, SectionHeader, Select } from "../ui";

function sevVariant(cat: string) {
  switch (cat as PredictiveRiskCategory) {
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

export function PredictiveIntelligencePanel() {
  const { token } = useAuth();
  const [range, setRange] = useState("all");
  const [riskCategory, setRiskCategory] = useState("");
  const [patternType, setPatternType] = useState("");

  const [data, setData] = useState<PredictiveDashboardResponse | null>(null);
  const [narrative, setNarrative] = useState<PredictiveNarrativeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetchPredictiveDashboard(token, {
        range,
        riskCategory: riskCategory || undefined,
        patternType: patternType || undefined
      });
      if (res && typeof res.coverage?.total_claims === "number") {
        setData(res);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load predictive intelligence.");
    } finally {
      setLoading(false);
    }
  }, [patternType, range, riskCategory, token]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleDiscover = async () => {
    if (!token) return;
    setBusy(true);
    try {
      await discoverEmergingPatterns(token, range);
      await load();
    } finally {
      setBusy(false);
    }
  };

  const handleNarrative = async () => {
    if (!token) return;
    setBusy(true);
    try {
      const res = await fetchPredictiveNarrative(token, undefined, range);
      setNarrative(res);
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <Card className="flex justify-center py-8">
        <LoadingSpinner label="Loading predictive intelligence..." />
      </Card>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-6">
      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-800">
          {error}
        </div>
      )}

      <Card className="space-y-4">
        <SectionHeader
          title="Predictive Intelligence & Early-Warning Insights"
          description={data.integrity_notice}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" variant="secondary" loading={busy} onClick={() => void handleDiscover()}>
                Discover Patterns
              </Button>
              <Button size="sm" variant="gold" loading={busy} onClick={() => void handleNarrative()}>
                Generate AI Predictive Brief
              </Button>
            </div>
          }
        />

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <Select
            label="Time Window"
            value={range}
            onChange={(e) => setRange(e.target.value)}
            options={[
              { value: "all", label: "All Time" },
              { value: "7d", label: "Last 7 Days" },
              { value: "30d", label: "Last 30 Days" },
              { value: "90d", label: "Last 90 Days" },
              { value: "12m", label: "Last 12 Months" }
            ]}
          />
          <Select
            label="Risk Category"
            value={riskCategory}
            onChange={(e) => setRiskCategory(e.target.value)}
            options={[
              { value: "", label: "All Categories" },
              { value: "Critical", label: "Critical" },
              { value: "High", label: "High" },
              { value: "Medium", label: "Medium" },
              { value: "Low", label: "Low" }
            ]}
          />
          <Select
            label="Pattern Type"
            value={patternType}
            onChange={(e) => setPatternType(e.target.value)}
            options={[
              { value: "", label: "All Patterns" },
              { value: "repeated_billing_combination", label: "Billing Combinations" },
              { value: "provider_patient_cluster", label: "Provider Clusters" },
              { value: "financial_behaviour", label: "Financial Outliers" },
              { value: "document_inconsistency", label: "Document Inconsistencies" },
              { value: "network_structure", label: "Network Structures" }
            ]}
          />
          <div className="rounded-xl border border-line-subtle bg-surface-muted p-3 text-xs">
            <p className="text-ink-muted">Assessment Coverage</p>
            <p className="font-display text-lg font-bold text-navy-900">
              {data.coverage.coverage_percentage}% ({data.coverage.assessed_claims}/{data.coverage.total_claims})
            </p>
          </div>
        </div>

        {/* Predictive & Anomaly Trend Chart */}
        {data.trends.length === 0 ? (
          <EmptyState
            title="No historical trend data"
            description="Ingest or create hospitalization claims to view monthly predictive risk and anomaly trends."
          />
        ) : (
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <RechartsTooltip />
                <Bar dataKey="claim_count" name="Claims" fill="#0f1e3a" radius={[4, 4, 0, 0]} />
                <Bar dataKey="high_risk_count" name="High/Critical Risk" fill="#d97706" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>

      {/* AI Predictive Narrative */}
      {narrative && (
        <Card className="space-y-3">
          <SectionHeader title={`AI Predictive Brief (${narrative.source})`} />
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-3 text-xs">
            <div className="rounded-xl border border-line-subtle p-3 space-y-1">
              <p className="font-semibold text-navy-900">Verified Facts</p>
              {narrative.verified_facts.map((f, i) => (
                <p key={i} className="text-ink-secondary">• {f.statement}</p>
              ))}
            </div>
            <div className="rounded-xl border border-line-subtle p-3 space-y-1">
              <p className="font-semibold text-navy-900">AI-Generated Hypotheses</p>
              {narrative.ai_generated_hypotheses.map((h, i) => (
                <p key={i} className="text-ink-secondary">• {h.hypothesis} ({h.uncertainty})</p>
              ))}
            </div>
            <div className="rounded-xl border border-line-subtle p-3 space-y-1">
              <p className="font-semibold text-navy-900">Recommendations</p>
              {narrative.recommendations.map((r, i) => (
                <p key={i} className="text-ink-secondary">• {r.action}</p>
              ))}
            </div>
          </div>
        </Card>
      )}

      {/* Prioritized Queue & Emerging Patterns */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="space-y-3">
          <SectionHeader title="Intelligent Investigation Priority Queue" />
          {data.prioritized_queue.length === 0 ? (
            <p className="text-xs text-ink-muted">No claims match the current filters.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {data.prioritized_queue.slice(0, 8).map((q) => (
                <div key={q.claim_id} className="rounded-xl border border-line-subtle p-3 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <Link to={`/claims/${q.claim_id}`} className="font-semibold text-blue-700 hover:underline">
                      {q.claim_number}
                    </Link>
                    <div className="flex items-center gap-1.5">
                      <Badge size="sm" variant={sevVariant(q.priority_category)}>
                        {q.priority_category} ({q.priority_score.toFixed(0)})
                      </Badge>
                      {q.investigation_id && (
                        <Link to={`/investigations/${q.investigation_id}`} className="text-navy-900 hover:underline">
                          Case #{q.investigation_id}
                        </Link>
                      )}
                    </div>
                  </div>
                  <p className="text-ink-secondary">{q.explanation}</p>
                  <p className="text-blue-800">Next: {q.suggested_next_action}</p>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="space-y-3">
          <SectionHeader title={`Emerging Patterns (${data.emerging_patterns.length})`} />
          {data.emerging_patterns.length === 0 ? (
            <p className="text-xs text-ink-muted">
              No emerging patterns discovered yet. Click "Discover Patterns" to scan authorized claims.
            </p>
          ) : (
            <div className="space-y-2 text-xs">
              {data.emerging_patterns.slice(0, 8).map((pat) => (
                <div key={pat.id} className="rounded-xl border border-line-subtle p-3 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <Badge size="sm" variant={sevVariant(pat.severity)}>{pat.severity}</Badge>
                      <span className="font-semibold text-navy-900">{pat.title}</span>
                    </div>
                    <Badge size="sm" variant="neutral">{pat.verification_status}</Badge>
                  </div>
                  <p className="text-ink-secondary">{pat.explanation}</p>
                  {pat.verification_status === "unverified" && token && (
                    <div className="flex gap-1.5 pt-1">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => void verifyEmergingPattern(token, pat.id, "verified").then(load)}
                      >
                        Verify
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => void verifyEmergingPattern(token, pat.id, "dismissed").then(load)}
                      >
                        Dismiss
                      </Button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Provider & Hospital Intelligence */}
      {(data.provider_profiles.length > 0 || data.hospital_profiles.length > 0) && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card className="space-y-3">
            <SectionHeader title="Provider Behavioural Profiles" />
            <div className="divide-y divide-line-subtle text-xs">
              {data.provider_profiles.slice(0, 6).map((p) => (
                <div key={p.provider_id} className="py-2 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold text-navy-900">{p.full_name} ({p.specialty})</p>
                    <p className="text-ink-muted">{p.limitation_note}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-semibold text-navy-900">{p.claim_count} claims</p>
                    <p className="text-ink-secondary">Avg ${p.avg_billed_amount.toFixed(0)}</p>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card className="space-y-3">
            <SectionHeader title="Hospital Behavioural Profiles" />
            <div className="divide-y divide-line-subtle text-xs">
              {data.hospital_profiles.slice(0, 6).map((h) => (
                <div key={h.hospital_id} className="py-2 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold text-navy-900">{h.name}</p>
                    <p className="text-ink-muted">{h.limitation_note}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-semibold text-navy-900">{h.claim_count} claims</p>
                    <p className="text-ink-secondary">Avg LOS {h.avg_los_days}d</p>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {/* Admin Model Governance */}
      {data.model_governance && (
        <Card className="space-y-2 text-xs">
          <SectionHeader
            title="ML Model Governance & Drift Indicators"
            description={data.model_governance.governance_notice}
          />
          <p className="text-ink-secondary">
            Registered Models: <strong>{data.model_governance.models.length}</strong> • Drift Status:{" "}
            <strong>{data.model_governance.drift_indicators.status}</strong> (n=
            {data.model_governance.drift_indicators.sample_size})
          </p>
          {data.model_governance.drift_indicators.warning && (
            <p className="text-amber-800">{data.model_governance.drift_indicators.warning}</p>
          )}
        </Card>
      )}
    </div>
  );
}
