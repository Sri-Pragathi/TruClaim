import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import {
  compareUnifiedAssessments,
  fetchLatestUnifiedAssessment,
  fetchUnifiedAssessmentHistory,
  runUnifiedAssessment
} from "../../services/unifiedIntelligenceService";
import type {
  AssessmentComparison,
  IntelligenceRiskCategory,
  UnifiedIntelligenceAssessment
} from "../../types/unifiedIntelligence";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  LoadingSpinner,
  SectionHeader,
  Select
} from "../ui";

function riskVariant(category: IntelligenceRiskCategory) {
  switch (category) {
    case "Low":
      return "success" as const;
    case "Medium":
      return "warning" as const;
    case "High":
      return "high" as const;
    case "Critical":
      return "danger" as const;
  }
}

interface UnifiedIntelligenceSectionProps {
  claimId: number;
  investigationId?: number | null;
}

export function UnifiedIntelligenceSection({
  claimId,
  investigationId
}: UnifiedIntelligenceSectionProps) {
  const { token } = useAuth();
  const [latest, setLatest] = useState<UnifiedIntelligenceAssessment | null>(null);
  const [history, setHistory] = useState<UnifiedIntelligenceAssessment[]>([]);
  const [comparison, setComparison] = useState<AssessmentComparison | null>(null);
  const [compareFrom, setCompareFrom] = useState<string>("");
  const [compareTo, setCompareTo] = useState<string>("");
  const [useAi, setUseAi] = useState(false);

  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadIntelligence = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [latestRes, histRes] = await Promise.all([
        fetchLatestUnifiedAssessment(token, claimId),
        fetchUnifiedAssessmentHistory(token, claimId)
      ]);
      setLatest(latestRes.assessment);
      setHistory(histRes.items);
      const [newestItem, prevItem] = histRes.items;
      if (newestItem && prevItem) {
        const newest = newestItem.assessment_version;
        const prev = prevItem.assessment_version;
        setCompareFrom(String(prev));
        setCompareTo(String(newest));
        const cmp = await compareUnifiedAssessments(token, claimId, prev, newest);
        setComparison(cmp);
      } else {
        setComparison(null);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load unified intelligence."
      );
    } finally {
      setLoading(false);
    }
  }, [claimId, token]);

  useEffect(() => {
    void loadIntelligence();
  }, [loadIntelligence]);

  const handleRunAssessment = async () => {
    if (!token) return;
    setRunning(true);
    setError(null);
    try {
      await runUnifiedAssessment(token, claimId, useAi);
      await loadIntelligence();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to generate unified assessment."
      );
    } finally {
      setRunning(false);
    }
  };

  const handleCompare = async () => {
    if (!token || !compareFrom || !compareTo) return;
    try {
      const cmp = await compareUnifiedAssessments(
        token,
        claimId,
        Number(compareFrom),
        Number(compareTo)
      );
      setComparison(cmp);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to compare assessments."
      );
    }
  };

  return (
    <Card id="unified-intelligence" className="space-y-5">
      <SectionHeader
        title="Unified Fraud Intelligence & Explainability"
        description="Consolidated, evidence-aware assessment combining Rules, ML Anomaly, Graph Network, Document OCR, Data Validation, and Investigation History."
        actions={
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-1.5 text-xs text-ink-secondary">
              <input
                type="checkbox"
                checked={useAi}
                onChange={(e) => setUseAi(e.target.checked)}
              />
              Gemini narrative
            </label>
            <Button
              size="sm"
              variant="gold"
              loading={running}
              onClick={() => void handleRunAssessment()}
            >
              Run Unified Assessment
            </Button>
          </div>
        }
      />

      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-8">
          <LoadingSpinner label="Loading unified intelligence..." />
        </div>
      ) : !latest ? (
        <EmptyState
          title="No unified intelligence assessment generated yet"
          description="Run a Unified Assessment to consolidate all available detection engines, document checks, and ranked risk factors."
        />
      ) : (
        <div className="space-y-5">
          {/* Score & Coverage Summary */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-line-subtle bg-surface-muted p-3.5">
              <p className="text-xs text-ink-muted">Unified Risk Score</p>
              <p className="font-display text-2xl font-bold text-navy-900">
                {latest.overall_score.toFixed(1)}
                <span className="text-xs font-normal text-ink-muted"> / 100</span>
              </p>
            </div>
            <div className="rounded-xl border border-line-subtle bg-surface-muted p-3.5">
              <p className="text-xs text-ink-muted">Risk Category</p>
              <div className="mt-1">
                <Badge variant={riskVariant(latest.risk_category)}>
                  {latest.risk_category}
                </Badge>
              </div>
            </div>
            <div className="rounded-xl border border-line-subtle bg-surface-muted p-3.5">
              <p className="text-xs text-ink-muted">Engine Coverage Confidence</p>
              <p className="font-display text-lg font-semibold text-navy-900">
                {latest.confidence_score !== null
                  ? `${Math.round(latest.confidence_score * 100)}%`
                  : "N/A"}
              </p>
              <p className="text-[11px] text-ink-muted">Data availability, not fraud probability</p>
            </div>
            <div className="rounded-xl border border-line-subtle bg-surface-muted p-3.5">
              <p className="text-xs text-ink-muted">Assessment Version</p>
              <p className="font-display text-lg font-semibold text-navy-900">
                v{latest.assessment_version}
              </p>
              <p className="text-[11px] text-ink-muted">
                Config v{latest.config_version} • {latest.methodology_version}
              </p>
            </div>
          </div>

          {/* Engine Breakdown */}
          <div>
            <h4 className="mb-2 font-display text-sm font-semibold text-navy-900">
              Engine Contribution Breakdown
            </h4>
            <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 lg:grid-cols-3">
              {latest.engine_contributions.map((eng) => (
                <div
                  key={eng.engine}
                  className="rounded-xl border border-line-subtle p-3 text-xs space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-navy-900">{eng.label}</span>
                    <Badge
                      size="sm"
                      variant={
                        eng.status === "available"
                          ? "success"
                          : eng.status === "failed"
                          ? "danger"
                          : "neutral"
                      }
                    >
                      {eng.status}
                    </Badge>
                  </div>
                  <p className="text-ink-secondary">
                    Score:{" "}
                    <strong>
                      {eng.raw_score !== null ? `${eng.raw_score.toFixed(1)}/100` : "Not available"}
                    </strong>{" "}
                    • Weight: {Math.round(eng.weight * 100)}%
                  </p>
                  <p className="text-[11px] text-ink-muted">
                    Version: {eng.version} • Signals: {eng.signal_count}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Ranked Risk Factors */}
          <div className="space-y-2">
            <h4 className="font-display text-sm font-semibold text-navy-900">
              Prioritized Risk Factors ({latest.ranked_factors.length})
            </h4>
            {latest.ranked_factors.length === 0 ? (
              <p className="text-xs text-ink-muted">
                No elevated risk factors detected across available engines.
              </p>
            ) : (
              <div className="space-y-2">
                {latest.ranked_factors.map((f) => (
                  <div
                    key={f.factor_id}
                    className="rounded-xl border border-line-subtle p-3.5 text-xs space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Badge size="sm" variant={riskVariant(f.severity)}>
                          #{f.rank} {f.severity}
                        </Badge>
                        <span className="font-semibold text-navy-900">{f.factor_name}</span>
                      </div>
                      <span className="text-ink-muted">
                        Engine: <strong>{f.contributing_engine}</strong>
                        {f.corroborated_by.length > 0
                          ? ` (+${f.corroborated_by.join(", ")})`
                          : ""}{" "}
                        • Contribution: +{f.contribution.toFixed(1)}
                      </span>
                    </div>
                    <p className="text-ink-secondary">{f.explanation}</p>
                    <p className="text-blue-800">
                      <strong>Verification step:</strong> {f.verification_action}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Explainable Narrative: Facts vs Hypotheses vs Recommendations */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="rounded-xl border border-line-subtle p-3.5 space-y-2">
              <h5 className="font-display text-xs font-semibold uppercase tracking-wide text-navy-900">
                Verified Facts
              </h5>
              <ul className="space-y-1.5 text-xs text-ink-secondary">
                {latest.explanation.verified_facts.map((fact, idx) => (
                  <li key={idx}>• {fact.statement}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-line-subtle p-3.5 space-y-2">
              <h5 className="font-display text-xs font-semibold uppercase tracking-wide text-navy-900">
                AI-Generated Hypotheses
              </h5>
              <ul className="space-y-1.5 text-xs text-ink-secondary">
                {latest.explanation.ai_generated_hypotheses.map((h, idx) => (
                  <li key={idx}>
                    • <strong>{h.hypothesis}</strong>{" "}
                    <span className="block text-[11px] text-ink-muted">
                      Uncertainty: {h.uncertainty}
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-line-subtle p-3.5 space-y-2">
              <h5 className="font-display text-xs font-semibold uppercase tracking-wide text-navy-900">
                Advisory Recommendations
              </h5>
              <ul className="space-y-1.5 text-xs text-ink-secondary">
                {latest.explanation.recommendations.map((rec, idx) => (
                  <li key={idx}>
                    • {rec.action}{" "}
                    <span className="text-[11px] text-ink-muted">({rec.addresses})</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Evidence Gaps & Mitigating Factors */}
          {(latest.missing_evidence.length > 0 || latest.mitigating_factors.length > 0) && (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {latest.missing_evidence.length > 0 && (
                <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3.5 text-xs text-amber-950 space-y-1">
                  <p className="font-semibold">Evidence Gaps & Reliability Limitations</p>
                  {latest.missing_evidence.map((gap, i) => (
                    <p key={i}>• {gap}</p>
                  ))}
                </div>
              )}
              {latest.mitigating_factors.length > 0 && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3.5 text-xs text-emerald-950 space-y-1">
                  <p className="font-semibold">Mitigating & Clean Evidence</p>
                  {latest.mitigating_factors.map((mit, i) => (
                    <p key={i}>• {mit.summary}</p>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Cross-Workspace Links */}
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <a href="#document-intelligence" className="font-medium text-blue-700 hover:underline">
              Jump to Document Intelligence
            </a>
            <Link to="/network" className="font-medium text-blue-700 hover:underline">
              Open Network Explorer
            </Link>
            {investigationId ? (
              <Link
                to={`/investigations/${investigationId}`}
                className="font-medium text-blue-700 hover:underline"
              >
                Open Investigation #{investigationId}
              </Link>
            ) : null}
          </div>

          {/* Assessment History & Comparison */}
          {history.length >= 2 && (
            <div className="rounded-xl border border-line-subtle p-3.5 space-y-3">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <h5 className="font-display text-xs font-semibold uppercase tracking-wide text-navy-900">
                  Assessment History Comparison ({history.length} versions)
                </h5>
                <div className="flex flex-wrap items-end gap-2">
                  <Select
                    label="From"
                    value={compareFrom}
                    onChange={(e) => setCompareFrom(e.target.value)}
                    options={history.map((h) => ({
                      value: String(h.assessment_version),
                      label: `v${h.assessment_version} (${h.overall_score})`
                    }))}
                  />
                  <Select
                    label="To"
                    value={compareTo}
                    onChange={(e) => setCompareTo(e.target.value)}
                    options={history.map((h) => ({
                      value: String(h.assessment_version),
                      label: `v${h.assessment_version} (${h.overall_score})`
                    }))}
                  />
                  <Button size="sm" variant="secondary" onClick={() => void handleCompare()}>
                    Compare
                  </Button>
                </div>
              </div>
              {comparison && (
                <div className="text-xs text-ink-secondary space-y-1">
                  <p>
                    <strong>v{comparison.from_version} → v{comparison.to_version}:</strong> Score
                    delta{" "}
                    <strong>
                      {comparison.score_delta >= 0
                        ? `+${comparison.score_delta}`
                        : comparison.score_delta}
                    </strong>{" "}
                    ({comparison.from_category} → {comparison.to_category})
                  </p>
                  <p>
                    Newly detected factors: {comparison.newly_detected_factors.length} • Resolved
                    factors: {comparison.resolved_factors.length}
                  </p>
                </div>
              )}
            </div>
          )}

          <p className="rounded-lg border border-line-subtle bg-surface-muted px-3.5 py-2 text-[11px] text-ink-muted">
            {latest.explanation.integrity_notice}
          </p>
        </div>
      )}
    </Card>
  );
}
