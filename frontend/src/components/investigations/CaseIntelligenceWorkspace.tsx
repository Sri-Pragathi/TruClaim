import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import {
  createCaseObjective,
  downloadCaseReport,
  fetchCaseAISummary,
  fetchCaseIntelligenceOverview,
  fetchCaseRelationshipGraph,
  linkClaimToCase,
  runCaseRiskAssessment,
  runCrossClaimCorrelation,
  updateCaseObjectiveStatus,
  verifyEvidenceCorrelation
} from "../../services/caseIntelligenceService";
import type {
  CaseAISummaryResponse,
  CaseIntelligenceOverview,
  CaseRelationshipGraphResponse,
  CaseRiskCategory
} from "../../types/caseIntelligence";
import type { GraphNodeData } from "../../types/graph";
import { CytoscapeNetworkCanvas } from "../graph/CytoscapeNetworkCanvas";
import { Badge, Button, Card, Input, LoadingSpinner, SectionHeader, Select } from "../ui";

function riskVariant(cat: CaseRiskCategory) {
  switch (cat) {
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

export function CaseIntelligenceWorkspace({ invId }: { invId: number }) {
  const { token } = useAuth();
  const [overview, setOverview] = useState<CaseIntelligenceOverview | null>(null);
  const [graph, setGraph] = useState<CaseRelationshipGraphResponse | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNodeData | null>(null);
  const [aiSummary, setAiSummary] = useState<CaseAISummaryResponse | null>(null);

  const [linkClaimId, setLinkClaimId] = useState("");
  const [linkReason, setLinkReason] = useState("");
  const [objTitle, setObjTitle] = useState("");
  const [aiQuestion, setAiQuestion] = useState("");
  const [relFilter, setRelFilter] = useState("");

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [ov, gr] = await Promise.all([
        fetchCaseIntelligenceOverview(token, invId),
        fetchCaseRelationshipGraph(token, invId, {
          relationshipType: relFilter || undefined
        })
      ]);
      if (ov && Array.isArray(ov.related_claims)) {
        setOverview(ov);
      }
      if (gr && gr.elements) {
        setGraph(gr);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load case intelligence.");
    } finally {
      setLoading(false);
    }
  }, [invId, relFilter, token]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleLinkClaim = async () => {
    if (!token || !linkClaimId.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await linkClaimToCase(token, invId, Number(linkClaimId), "related", linkReason);
      setLinkClaimId("");
      setLinkReason("");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to link claim.");
    } finally {
      setBusy(false);
    }
  };

  const handleAddObjective = async () => {
    if (!token || !objTitle.trim()) return;
    setBusy(true);
    try {
      await createCaseObjective(token, invId, objTitle);
      setObjTitle("");
      await loadAll();
    } finally {
      setBusy(false);
    }
  };

  const handleRunCorrelations = async () => {
    if (!token) return;
    setBusy(true);
    try {
      await runCrossClaimCorrelation(token, invId);
      await loadAll();
    } finally {
      setBusy(false);
    }
  };

  const handleRunCaseRisk = async () => {
    if (!token) return;
    setBusy(true);
    try {
      await runCaseRiskAssessment(token, invId);
      await loadAll();
    } finally {
      setBusy(false);
    }
  };

  const handleAskAI = async (q?: string) => {
    if (!token) return;
    setBusy(true);
    try {
      const res = await fetchCaseAISummary(token, invId, q ?? (aiQuestion || undefined));
      setAiSummary(res);
    } finally {
      setBusy(false);
    }
  };

  const handleExport = async (fmt: "pdf" | "csv" | "xlsx") => {
    if (!token) return;
    const blob = await downloadCaseReport(token, invId, fmt);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `truclaim_case_${invId}_report.${fmt}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <Card className="flex justify-center py-10">
        <LoadingSpinner label="Loading case intelligence..." />
      </Card>
    );
  }

  if (!overview) return null;

  return (
    <div className="space-y-6">
      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-800">
          {error}
        </div>
      )}

      {/* Case Overview, Related Claims & Export */}
      <Card className="space-y-4">
        <SectionHeader
          title="Case Intelligence & Multi-Claim Overview"
          description="Consolidated view of linked claims, involved entities, objectives, cross-claim correlations, and case-level risk."
          actions={
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={() => void handleExport("pdf")}>
                Export PDF
              </Button>
              <Button size="sm" variant="secondary" onClick={() => void handleExport("csv")}>
                Export CSV
              </Button>
              <Button size="sm" variant="secondary" onClick={() => void handleExport("xlsx")}>
                Export XLSX
              </Button>
            </div>
          }
        />

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
          <div className="rounded-xl border border-line-subtle bg-surface-muted p-3">
            <p className="text-ink-muted">Linked Claims</p>
            <p className="font-display text-xl font-bold text-navy-900">
              {overview.related_claims.length}
            </p>
          </div>
          <div className="rounded-xl border border-line-subtle bg-surface-muted p-3">
            <p className="text-ink-muted">Patients / Providers</p>
            <p className="font-display text-xl font-bold text-navy-900">
              {overview.entities.patients.length} / {overview.entities.providers.length}
            </p>
          </div>
          <div className="rounded-xl border border-line-subtle bg-surface-muted p-3">
            <p className="text-ink-muted">Correlations</p>
            <p className="font-display text-xl font-bold text-navy-900">
              {overview.correlations.length}
            </p>
          </div>
          <div className="rounded-xl border border-line-subtle bg-surface-muted p-3">
            <p className="text-ink-muted">Case Risk Score</p>
            <div className="flex items-center gap-2 mt-0.5">
              <span className="font-display text-xl font-bold text-navy-900">
                {overview.latest_case_risk
                  ? overview.latest_case_risk.overall_score.toFixed(1)
                  : "—"}
              </span>
              {overview.latest_case_risk && (
                <Badge size="sm" variant={riskVariant(overview.latest_case_risk.risk_category)}>
                  {overview.latest_case_risk.risk_category}
                </Badge>
              )}
            </div>
          </div>
        </div>

        {/* Related Claims List + Link Form */}
        <div className="space-y-2 text-xs">
          <h4 className="font-display text-sm font-semibold text-navy-900">Related Claims</h4>
          <div className="divide-y divide-line-subtle rounded-xl border border-line-subtle">
            {overview.related_claims.map((c) => (
              <div key={c.claim_id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                <div>
                  <Link to={`/claims/${c.claim_id}`} className="font-semibold text-blue-700 hover:underline">
                    {c.claim_number}
                  </Link>{" "}
                  <Badge size="sm" variant="neutral">{c.relationship_role}</Badge>
                  <span className="ml-2 text-ink-muted">{c.primary_diagnosis_code} • ${c.total_billed_amount.toFixed(2)}</span>
                </div>
                <span className="text-ink-secondary">{c.link_reason}</span>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-end gap-2 pt-2">
            <Input
              label="Link Claim ID"
              type="number"
              value={linkClaimId}
              onChange={(e) => setLinkClaimId(e.target.value)}
              placeholder="Claim ID"
            />
            <Input
              label="Link Reason"
              value={linkReason}
              onChange={(e) => setLinkReason(e.target.value)}
              placeholder="Reason for linking"
            />
            <Button size="sm" variant="primary" disabled={busy} onClick={() => void handleLinkClaim()}>
              Link Claim
            </Button>
          </div>
        </div>

        {/* Case Objectives */}
        <div className="space-y-2 text-xs">
          <h4 className="font-display text-sm font-semibold text-navy-900">Case Objectives</h4>
          <div className="flex flex-wrap items-end gap-2">
            <div className="flex-1 min-w-[200px]">
              <Input
                label="New Objective"
                value={objTitle}
                onChange={(e) => setObjTitle(e.target.value)}
                placeholder="e.g., Verify attending provider credentialing"
              />
            </div>
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => void handleAddObjective()}>
              Add Objective
            </Button>
          </div>
          {overview.objectives.map((obj) => (
            <div key={obj.id} className="flex items-center justify-between rounded-lg border border-line-subtle px-3 py-2">
              <span className={obj.status === "completed" ? "line-through text-ink-muted" : "text-navy-900 font-medium"}>
                {obj.title}
              </span>
              <Select
                label="Status"
                value={obj.status}
                onChange={(e) =>
                  token &&
                  void updateCaseObjectiveStatus(
                    token,
                    invId,
                    obj.id,
                    e.target.value as typeof obj.status
                  ).then(loadAll)
                }
                options={[
                  { value: "pending", label: "Pending" },
                  { value: "in_progress", label: "In Progress" },
                  { value: "completed", label: "Completed" },
                  { value: "blocked", label: "Blocked" }
                ]}
              />
            </div>
          ))}
        </div>
      </Card>

      {/* Cross-Claim Evidence Correlation & Case Risk */}
      <Card className="space-y-4">
        <SectionHeader
          title="Cross-Claim Evidence Correlations & Case Risk"
          actions={
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" loading={busy} onClick={() => void handleRunCorrelations()}>
                Run Cross-Claim Correlation
              </Button>
              <Button size="sm" variant="gold" loading={busy} onClick={() => void handleRunCaseRisk()}>
                Run Case Risk Assessment
              </Button>
            </div>
          }
        />

        {overview.correlations.length === 0 ? (
          <p className="text-xs text-ink-muted">
            No cross-claim correlations recorded yet. Click "Run Cross-Claim Correlation" to analyze linked and authorized claims.
          </p>
        ) : (
          <div className="space-y-2 text-xs">
            {overview.correlations.map((corr) => (
              <div key={corr.id} className="rounded-xl border border-line-subtle p-3 space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge size="sm" variant={riskVariant(corr.severity)}>{corr.severity}</Badge>
                    <span className="font-semibold text-navy-900">{corr.correlation_type}</span>
                    <Badge size="sm" variant="neutral">{corr.verification_status}</Badge>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {corr.verification_status === "unverified" && token && (
                      <>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() =>
                            void verifyEvidenceCorrelation(token, invId, corr.id, "verified").then(loadAll)
                          }
                        >
                          Verify
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            void verifyEvidenceCorrelation(token, invId, corr.id, "dismissed").then(loadAll)
                          }
                        >
                          Dismiss
                        </Button>
                      </>
                    )}
                  </div>
                </div>
                <p className="text-ink-secondary">{corr.explanation}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Evidence Relationship Explorer */}
      {graph && (
        <Card className="space-y-4">
          <SectionHeader
            title={`Evidence Relationship Explorer (${graph.node_count} nodes, ${graph.edge_count} edges)`}
            actions={
              <Select
                label="Filter Relationship"
                value={relFilter}
                onChange={(e) => setRelFilter(e.target.value)}
                options={[
                  { value: "", label: "All relationships" },
                  { value: "case_claim", label: "Case Claims" },
                  { value: "claim_provider", label: "Providers" },
                  { value: "claim_document", label: "Documents" },
                  { value: "detection_signal", label: "Detection Signals" },
                  { value: "shared_provider", label: "Shared Provider Correlation" }
                ]}
              />
            }
          />
          <CytoscapeNetworkCanvas
            elements={graph.elements}
            selectedNodeId={selectedNode?.id ?? null}
            onSelectNode={(n) => setSelectedNode(n)}
          />
          {selectedNode && (
            <div className="rounded-lg border border-line-subtle bg-surface-muted px-3 py-2 text-xs text-navy-900">
              Selected: <strong>{selectedNode.label}</strong> ({selectedNode.entity_type})
            </div>
          )}
        </Card>
      )}

      {/* AI Case Investigation Assistant */}
      <Card className="space-y-4">
        <SectionHeader
          title="AI Case Investigation Assistant"
          description="Evidence-grounded case summary separating Verified Facts, AI-Generated Hypotheses, and Recommendations."
        />
        <div className="flex flex-wrap items-end gap-2">
          <div className="flex-1 min-w-[240px]">
            <Input
              label="Ask Case Assistant"
              value={aiQuestion}
              onChange={(e) => setAiQuestion(e.target.value)}
              placeholder="Ask about cross-claim patterns, evidence gaps, or next steps"
            />
          </div>
          <Button size="sm" variant="primary" loading={busy} onClick={() => void handleAskAI()}>
            Generate Case Summary
          </Button>
        </div>

        {aiSummary && (
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-3 text-xs">
            <div className="rounded-xl border border-line-subtle p-3 space-y-1">
              <p className="font-semibold text-navy-900">Verified Facts</p>
              {aiSummary.verified_facts.map((f, i) => (
                <p key={i} className="text-ink-secondary">• {f.statement}</p>
              ))}
            </div>
            <div className="rounded-xl border border-line-subtle p-3 space-y-1">
              <p className="font-semibold text-navy-900">AI-Generated Hypotheses</p>
              {aiSummary.ai_generated_hypotheses.map((h, i) => (
                <p key={i} className="text-ink-secondary">• {h.hypothesis} ({h.uncertainty})</p>
              ))}
            </div>
            <div className="rounded-xl border border-line-subtle p-3 space-y-1">
              <p className="font-semibold text-navy-900">Recommendations</p>
              {aiSummary.recommendations.map((r, i) => (
                <p key={i} className="text-ink-secondary">• {r.action}</p>
              ))}
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
