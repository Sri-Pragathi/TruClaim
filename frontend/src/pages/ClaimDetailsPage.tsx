import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Permission } from "../auth/permissions";
import { ClaimFormModal } from "../components/claims/ClaimFormModal";
import { FloatingCopilotAssistant } from "../components/copilot/FloatingCopilotAssistant";
import { DocumentIntelligencePanel } from "../components/documents/DocumentIntelligencePanel";
import { UnifiedIntelligenceSection } from "../components/intelligence/UnifiedIntelligenceSection";
import { PageTransition } from "../components/motion";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  PageHeader,
  SectionHeader,
  Select,
  Skeleton
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../services/api";
import {
  assignClaimInvestigator,
  evaluateClaimAnomaly,
  evaluateClaimRules,
  fetchClaimDetails,
  fetchClaimsMetadata,
  transitionClaimStatus,
  updateClaim
} from "../services/claimsService";
import type { ClaimDetails, ClaimsMetadataResponse, RiskCategory } from "../types/claims";

function riskBadgeVariant(category: RiskCategory) {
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

export function ClaimDetailsPage() {
  const { claimId } = useParams<{ claimId: string }>();
  const numericId = Number(claimId);
  const { token, hasPermission } = useAuth();

  const [claim, setClaim] = useState<ClaimDetails | null>(null);
  const [metadata, setMetadata] = useState<ClaimsMetadataResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [editOpen, setEditOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<
    "overview" | "intelligence" | "documents" | "all"
  >("overview");

  // Status transition controls
  const [targetStatus, setTargetStatus] = useState("");
  const [statusReason, setStatusReason] = useState("");
  const [confirmStatusOpen, setConfirmStatusOpen] = useState(false);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);

  // Assignment controls
  const [selectedInvestigatorId, setSelectedInvestigatorId] = useState("");
  const [assignPriority, setAssignPriority] = useState("medium");
  const [confirmAssignOpen, setConfirmAssignOpen] = useState(false);
  const [assignError, setAssignError] = useState<string | null>(null);
  const [isAssigning, setIsAssigning] = useState(false);

  // Rule evaluation controls
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [evalError, setEvalError] = useState<string | null>(null);

  // ML Anomaly evaluation controls
  const [isEvaluatingAnomaly, setIsEvaluatingAnomaly] = useState(false);
  const [anomalyError, setAnomalyError] = useState<string | null>(null);

  const loadDetails = useCallback(async () => {
    if (!token || Number.isNaN(numericId)) return;
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const res = await fetchClaimDetails(token, numericId);
      setClaim(res.claim);
      setTargetStatus(res.claim.allowed_transitions[0] ?? "");
      if (res.claim.investigation_assignment?.assigned_investigator) {
        setSelectedInvestigatorId(
          String(res.claim.investigation_assignment.assigned_investigator.id)
        );
      }
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError ? err.message : "Unable to load claim details."
      );
    } finally {
      setIsLoading(false);
    }
  }, [token, numericId]);

  useEffect(() => {
    void loadDetails();
  }, [loadDetails]);

  useEffect(() => {
    if (!token) return;
    void fetchClaimsMetadata(token)
      .then((meta) => {
        setMetadata(meta);
        if (!selectedInvestigatorId && meta.investigators[0]) {
          setSelectedInvestigatorId(String(meta.investigators[0].id));
        }
      })
      .catch(() => {});
  }, [token, selectedInvestigatorId]);

  const handleEditSubmit = async (payload: Record<string, unknown>) => {
    if (!token || !claim) return;
    const res = await updateClaim(token, claim.id, payload);
    setClaim(res.claim);
  };

  const handleConfirmStatusTransition = async () => {
    if (!token || !claim || !targetStatus) return;
    setStatusError(null);
    if (!statusReason.trim()) {
      setStatusError("Please provide a reason for the status transition.");
      setConfirmStatusOpen(false);
      return;
    }
    setIsUpdatingStatus(true);
    try {
      const res = await transitionClaimStatus(token, claim.id, {
        new_status: targetStatus,
        reason: statusReason.trim()
      });
      setClaim(res.claim);
      setTargetStatus(res.claim.allowed_transitions[0] ?? "");
      setStatusReason("");
      setConfirmStatusOpen(false);
    } catch (err) {
      setStatusError(
        err instanceof ApiError ? err.message : "Status transition failed."
      );
      setConfirmStatusOpen(false);
    } finally {
      setIsUpdatingStatus(false);
    }
  };

  const handleConfirmAssign = async () => {
    if (!token || !claim || !selectedInvestigatorId) return;
    setAssignError(null);
    setIsAssigning(true);
    try {
      const res = await assignClaimInvestigator(token, claim.id, {
        investigator_id: Number(selectedInvestigatorId),
        priority: assignPriority
      });
      setClaim(res.claim);
      setConfirmAssignOpen(false);
    } catch (err) {
      setAssignError(
        err instanceof ApiError ? err.message : "Assignment failed."
      );
      setConfirmAssignOpen(false);
    } finally {
      setIsAssigning(false);
    }
  };

  const handleRunRuleEvaluation = async () => {
    if (!token || !claim) return;
    setEvalError(null);
    setIsEvaluating(true);
    try {
      const res = await evaluateClaimRules(token, claim.id);
      setClaim({
        ...claim,
        risk_assessment: res.risk_assessment,
        detection_signals: res.detection_signals
      });
      if (activeTab !== "all") {
        setActiveTab("intelligence");
      }
    } catch (err) {
      setEvalError(
        err instanceof ApiError ? err.message : "Rule evaluation failed."
      );
    } finally {
      setIsEvaluating(false);
    }
  };

  const handleRunAnomalyEvaluation = async () => {
    if (!token || !claim) return;
    setAnomalyError(null);
    setIsEvaluatingAnomaly(true);
    try {
      const res = await evaluateClaimAnomaly(token, claim.id);
      setClaim({
        ...claim,
        anomaly_assessment: res.anomaly_assessment
      });
      if (activeTab !== "all") {
        setActiveTab("intelligence");
      }
    } catch (err) {
      setAnomalyError(
        err instanceof ApiError ? err.message : "ML anomaly evaluation failed."
      );
    } finally {
      setIsEvaluatingAnomaly(false);
    }
  };

  const canEdit = hasPermission(Permission.CLAIMS_EDIT);
  const canAssign = hasPermission(Permission.CLAIMS_ASSIGN);
  const canUpdateStatus = hasPermission(Permission.CLAIMS_STATUS_UPDATE);

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton variant="text" className="w-1/3" />
        <Skeleton variant="card" />
        <Skeleton variant="card" />
      </div>
    );
  }

  if (errorMessage || !claim) {
    return (
      <div className="space-y-4">
        <div
          role="alert"
          className="rounded-xl border border-status-danger-border bg-status-danger-bg p-5 text-sm text-status-danger"
        >
          {errorMessage ?? "Claim not found."}
        </div>
        <Link to="/claims">
          <Button variant="secondary">Back to Claims</Button>
        </Link>
      </div>
    );
  }

  return (
    <PageTransition className="space-y-6">
      <PageHeader
        eyebrow="Claim Details Workspace"
        title={claim.claim_number}
        subtitle={`Primary Diagnosis: ${claim.hospitalization.primary_diagnosis_code} • ${claim.hospitalization.length_of_stay_days} days inpatient stay`}
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <Link to="/claims">
              <Button variant="secondary">Back to Claims</Button>
            </Link>
            <Button
              variant="primary"
              loading={isEvaluating}
              onClick={() => void handleRunRuleEvaluation()}
            >
              Run Rule Evaluation
            </Button>
            <Button
              variant="secondary"
              loading={isEvaluatingAnomaly}
              onClick={() => void handleRunAnomalyEvaluation()}
            >
              Run ML Anomaly Check
            </Button>
            {canEdit && (
              <Button variant="gold" onClick={() => setEditOpen(true)}>
                Edit Claim
              </Button>
            )}
          </div>
        }
      />

      {/* Workspace Section Tabs */}
      <div
        role="tablist"
        aria-label="Claim workspace sections"
        className="flex flex-wrap gap-2 border-b border-line-subtle pb-3"
      >
        {(
          [
            { id: "overview", label: "Overview & Billing" },
            { id: "intelligence", label: "AI & Risk Intelligence" },
            { id: "documents", label: "Documents & OCR" },
            { id: "all", label: "All Sections" }
          ] as const
        ).map((tab) => (
          <Button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            size="sm"
            variant={activeTab === tab.id ? "primary" : "secondary"}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </Button>
        ))}
      </div>

      {/* 1. Claim Overview & 7. Current Status */}
      {(activeTab === "overview" || activeTab === "all") && (
      <>
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2 space-y-3">
          <SectionHeader title="1. Claim Overview" />
          <div className="grid gap-3 sm:grid-cols-2 text-sm">
            <p><span className="font-medium text-navy-900">Claim Reference:</span> {claim.claim_number}</p>
            <p><span className="font-medium text-navy-900">Current Status:</span> <Badge variant="blue">{claim.status}</Badge></p>
            <p><span className="font-medium text-navy-900">Created:</span> {claim.created_at?.slice(0, 10) ?? "—"}</p>
            <p><span className="font-medium text-navy-900">Last Updated:</span> {claim.updated_at?.slice(0, 10) ?? "—"}</p>
          </div>
        </Card>

        <Card className="space-y-3">
          <SectionHeader title="7. Current Status & Lifecycle" />
          {statusError && (
            <p role="alert" className="text-xs font-medium text-status-danger">
              {statusError}
            </p>
          )}
          {canUpdateStatus && claim.allowed_transitions.length > 0 ? (
            <div className="space-y-3">
              <Select
                label="Next Status"
                value={targetStatus}
                onChange={(e) => setTargetStatus(e.target.value)}
                options={claim.allowed_transitions.map((s) => ({
                  value: s,
                  label: s
                }))}
              />
              <Input
                label="Transition Reason"
                placeholder="Required audit reason"
                value={statusReason}
                onChange={(e) => setStatusReason(e.target.value)}
              />
              <Button
                variant="primary"
                size="sm"
                onClick={() => setConfirmStatusOpen(true)}
                disabled={!targetStatus}
              >
                Update Status
              </Button>
            </div>
          ) : (
            <p className="text-xs text-ink-secondary">
              No status transitions available for your role in state{" "}
              <strong>{claim.status}</strong>.
            </p>
          )}
        </Card>
      </div>

      {/* 2. Patient Info & 3. Hospital/Provider Info */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-3">
          <SectionHeader title="2. Patient Information" description="De-identified minimum necessary fields." />
          {claim.patient ? (
            <div className="grid gap-2 sm:grid-cols-2 text-sm">
              <p><span className="font-medium text-navy-900">Patient Ref:</span> {claim.patient.external_patient_ref}</p>
              <p><span className="font-medium text-navy-900">Age Band:</span> {claim.patient.age_band}</p>
              <p><span className="font-medium text-navy-900">Gender:</span> {claim.patient.gender}</p>
              <p><span className="font-medium text-navy-900">Region:</span> {claim.patient.region}</p>
            </div>
          ) : (
            <p className="text-sm text-ink-secondary">Unavailable</p>
          )}
        </Card>

        <Card className="space-y-3">
          <SectionHeader title="3. Hospital & Provider Information" />
          {claim.hospital && (
            <p className="text-sm">
              <span className="font-medium text-navy-900">Hospital:</span> {claim.hospital.name} ({claim.hospital.hospital_code}, {claim.hospital.city})
            </p>
          )}
          {claim.providers.length === 0 ? (
            <p className="text-xs text-ink-muted">No provider links recorded on this claim.</p>
          ) : (
            <ul className="space-y-1 text-sm">
              {claim.providers.map((p) => (
                <li key={`${p.id}-${p.provider_role}`}>
                  <span className="font-medium text-navy-900">{p.full_name}</span> — {p.specialty} ({p.provider_role})
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {/* 4. Hospitalization Details & 5. Financial Summary */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-3">
          <SectionHeader title="4. Hospitalization Details" />
          <div className="grid gap-2 sm:grid-cols-2 text-sm">
            <p><span className="font-medium text-navy-900">Admission:</span> {claim.hospitalization.admission_date.slice(0, 10)}</p>
            <p><span className="font-medium text-navy-900">Discharge:</span> {claim.hospitalization.discharge_date.slice(0, 10)}</p>
            <p><span className="font-medium text-navy-900">Length of Stay:</span> {claim.hospitalization.length_of_stay_days} days</p>
            <p><span className="font-medium text-navy-900">Admission Type:</span> {claim.hospitalization.admission_type}</p>
            <p><span className="font-medium text-navy-900">Primary Diagnosis:</span> {claim.hospitalization.primary_diagnosis_code}</p>
          </div>
        </Card>

        <Card className="space-y-3">
          <SectionHeader title="5. Financial Summary" />
          <div className="grid gap-2 sm:grid-cols-2 text-sm">
            <p><span className="font-medium text-navy-900">Total Billed:</span> ${claim.financials.total_billed_amount}</p>
            <p><span className="font-medium text-navy-900">Approved Amount:</span> {claim.financials.approved_amount ? `$${claim.financials.approved_amount}` : "Pending"}</p>
            {claim.financials.policy && (
              <>
                <p><span className="font-medium text-navy-900">Policy #:</span> {claim.financials.policy.policy_number}</p>
                <p><span className="font-medium text-navy-900">Insurer:</span> {claim.financials.policy.insurer_name}</p>
              </>
            )}
          </div>
        </Card>
      </div>

      {/* 6. Claim Items */}
      <Card className="space-y-4">
        <SectionHeader title="6. Claim Items" description="Itemized inpatient charges." />
        {claim.items.length === 0 ? (
          <EmptyState title="No Line Items" description="No itemized charges attached to this claim." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line-subtle text-xs uppercase text-ink-muted">
                <tr>
                  <th className="py-2 pr-4">Code</th>
                  <th className="py-2 pr-4">Category</th>
                  <th className="py-2 pr-4">Description</th>
                  <th className="py-2 pr-4">Qty</th>
                  <th className="py-2 pr-4">Unit Price</th>
                  <th className="py-2">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line-subtle">
                {claim.items.map((item) => (
                  <tr key={item.id}>
                    <td className="py-2 pr-4 font-medium">{item.item_code}</td>
                    <td className="py-2 pr-4">{item.category}</td>
                    <td className="py-2 pr-4">{item.description}</td>
                    <td className="py-2 pr-4">{item.quantity}</td>
                    <td className="py-2 pr-4">${item.unit_price}</td>
                    <td className="py-2 font-medium">${item.total_price}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* 8. Status History & 9. Investigation Assignment */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <SectionHeader title="8. Status History" />
          <ul className="divide-y divide-line-subtle text-sm">
            {claim.status_history.map((h) => (
              <li key={h.id} className="py-2.5 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-navy-900">
                    {h.previous_status ? `${h.previous_status} → ` : ""}
                    {h.new_status}
                  </span>
                  <span className="text-xs text-ink-muted">
                    {h.changed_at?.slice(0, 10) ?? "—"}
                  </span>
                </div>
                {h.reason && <p className="text-xs text-ink-secondary">{h.reason}</p>}
              </li>
            ))}
          </ul>
        </Card>

        <Card className="space-y-4">
          <SectionHeader title="9. Investigation Assignment" />
          {claim.investigation_assignment?.assigned_investigator ? (
            <div className="rounded-lg border border-line-subtle bg-surface-muted p-3 text-sm space-y-1">
              <p className="font-medium text-navy-900">
                Assigned to: {claim.investigation_assignment.assigned_investigator.full_name}
              </p>
              <p className="text-xs text-ink-secondary">
                Case Status: {claim.investigation_assignment.status} • Priority: {claim.investigation_assignment.priority}
              </p>
            </div>
          ) : (
            <p className="text-sm text-ink-secondary">Not yet assigned to an investigator.</p>
          )}

          {assignError && (
            <p role="alert" className="text-xs font-medium text-status-danger">
              {assignError}
            </p>
          )}

          {canAssign && (
            <div className="space-y-3 border-t border-line-subtle pt-3">
              <Select
                label="Assign Investigator"
                value={selectedInvestigatorId}
                onChange={(e) => setSelectedInvestigatorId(e.target.value)}
                options={(metadata?.investigators ?? []).map((inv) => ({
                  value: String(inv.id),
                  label: `${inv.full_name} (${inv.email})`
                }))}
                placeholder="Select investigator"
              />
              <Select
                label="Case Priority"
                value={assignPriority}
                onChange={(e) => setAssignPriority(e.target.value)}
                options={[
                  { value: "low", label: "Low" },
                  { value: "medium", label: "Medium" },
                  { value: "high", label: "High" },
                  { value: "critical", label: "Critical" }
                ]}
              />
              <Button
                size="sm"
                variant="gold"
                onClick={() => setConfirmAssignOpen(true)}
                disabled={!selectedInvestigatorId}
              >
                {claim.investigation_assignment ? "Reassign Investigator" : "Assign Investigator"}
              </Button>
            </div>
          )}
        </Card>
      </div>
      </>
      )}

      {/* 10. Available Documents & Document Intelligence */}
      {(activeTab === "documents" || activeTab === "all") && (
      <div id="document-intelligence">
        <DocumentIntelligencePanel claimId={claim.id} />
      </div>
      )}

      {(activeTab === "intelligence" || activeTab === "all") && (
      <>
      {evalError && (
        <div
          role="alert"
          className="rounded-xl border border-status-danger-border bg-status-danger-bg p-4 text-sm text-status-danger"
        >
          {evalError}
        </div>
      )}

      {/* 11. Risk Assessment (only when actual data exists) */}
      {claim.risk_assessment && (
        <Card className="space-y-3">
          <SectionHeader
            title="11. Risk Assessment"
            description={`Last evaluated: ${claim.risk_assessment.assessed_at.slice(0, 19).replace("T", " ")} UTC`}
          />
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <Badge variant={riskBadgeVariant(claim.risk_assessment.risk_category)}>
              {claim.risk_assessment.risk_category} Risk
            </Badge>
            <span>
              Overall Score: <strong>{claim.risk_assessment.overall_score}</strong> / 100
            </span>
          </div>
          <p className="text-sm text-ink-secondary">
            {claim.risk_assessment.explanation_summary}
          </p>
        </Card>
      )}

      {/* 12. Detection Signals (only when actual data exists) */}
      {claim.detection_signals.length > 0 && (
        <Card className="space-y-4">
          <SectionHeader
            title="12. Detection Signals"
            description="Individual rule-based indicators with observed values and evidence references."
          />
          <ul className="divide-y divide-line-subtle text-sm">
            {claim.detection_signals.map((sig) => (
              <li key={sig.id} className="py-3 space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={riskBadgeVariant(sig.severity)}>
                      {sig.severity}
                    </Badge>
                    <span className="font-semibold text-navy-900">
                      {sig.signal_name}
                    </span>
                    <span className="text-xs text-ink-muted">
                      ({sig.signal_code}
                      {sig.rule_version ? ` v${sig.rule_version}` : ""})
                    </span>
                  </div>
                  {sig.category && <Badge variant="neutral">{sig.category}</Badge>}
                </div>
                {sig.description && (
                  <p className="text-xs text-ink-muted">{sig.description}</p>
                )}
                <p className="text-sm text-ink-secondary">{sig.explanation}</p>
                {(sig.observed_value || sig.expected_value) && (
                  <p className="text-xs text-ink-secondary">
                    {sig.observed_value && (
                      <span>
                        <strong>Observed:</strong> {sig.observed_value}
                      </span>
                    )}
                    {sig.expected_value && (
                      <span className="ml-3">
                        <strong>Expected:</strong> {sig.expected_value}
                      </span>
                    )}
                  </p>
                )}
                {sig.evidence_references && sig.evidence_references.length > 0 && (
                  <p className="text-xs text-ink-muted">
                    <strong>Evidence:</strong> {sig.evidence_references.join(", ")}
                  </p>
                )}
              </li>
            ))}
          </ul>
        </Card>
      )}

      {anomalyError && (
        <div
          role="alert"
          className="rounded-xl border border-status-danger-border bg-status-danger-bg p-4 text-sm text-status-danger"
        >
          {anomalyError}
        </div>
      )}

      {/* 13. ML Anomaly Assessment (Isolation Forest + SHAP) */}
      {claim.anomaly_assessment && (
        <Card className="space-y-4">
          <SectionHeader
            title="13. ML Anomaly Assessment"
            description={
              claim.anomaly_assessment.evaluated_at
                ? `Evaluated: ${claim.anomaly_assessment.evaluated_at.slice(0, 19).replace("T", " ")} UTC • Model: ${claim.anomaly_assessment.model_version ?? "unknown"} (${claim.anomaly_assessment.explanation_method ?? "SHAP"})`
                : "Isolation Forest unsupervised anomaly assessment"
            }
          />
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <Badge variant={riskBadgeVariant(claim.anomaly_assessment.severity)}>
              {claim.anomaly_assessment.anomaly_classification}
            </Badge>
            <span>
              Anomaly Score:{" "}
              <strong>{claim.anomaly_assessment.anomaly_score.toFixed(2)}</strong> / 100
            </span>
          </div>
          <p className="text-sm text-ink-secondary">
            {claim.anomaly_assessment.explanation_summary}
          </p>
          {claim.anomaly_assessment.top_contributing_features.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs sm:text-sm">
                <thead className="border-b border-line-subtle text-xs uppercase text-ink-muted">
                  <tr>
                    <th className="py-2 pr-4">Feature</th>
                    <th className="py-2 pr-4">Observed Value</th>
                    <th className="py-2">SHAP Contribution</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line-subtle">
                  {claim.anomaly_assessment.top_contributing_features.map((feat) => (
                    <tr key={feat.feature}>
                      <td className="py-2 pr-4">
                        <span className="font-medium text-navy-900">{feat.feature}</span>
                        <span className="block text-xs text-ink-muted">{feat.description}</span>
                      </td>
                      <td className="py-2 pr-4 text-ink-secondary">{feat.observed_value}</td>
                      <td className="py-2 font-medium text-navy-900">
                        {feat.contribution > 0 ? `+${feat.contribution}` : feat.contribution}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {claim.anomaly_assessment.limitations_note && (
            <p className="rounded-lg border border-line-subtle bg-surface-muted px-3.5 py-2.5 text-xs text-ink-secondary">
              {claim.anomaly_assessment.limitations_note}
            </p>
          )}
        </Card>
      )}

      <UnifiedIntelligenceSection
        claimId={claim.id}
        investigationId={claim.investigation_assignment?.investigation_id}
      />
      </>
      )}

      <ClaimFormModal
        isOpen={editOpen}
        onClose={() => setEditOpen(false)}
        metadata={metadata}
        existingClaim={claim}
        onSubmit={handleEditSubmit}
      />

      <Modal
        isOpen={confirmStatusOpen}
        onClose={() => setConfirmStatusOpen(false)}
        title="Confirm Claim Status Change"
        description={`Transition ${claim.claim_number} from '${claim.status}' to '${targetStatus}'?`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmStatusOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              loading={isUpdatingStatus}
              onClick={() => void handleConfirmStatusTransition()}
            >
              Confirm Transition
            </Button>
          </>
        }
      >
        <p className="text-sm text-ink-secondary">
          Reason: <strong>{statusReason || "(missing reason)"}</strong>
        </p>
      </Modal>

      <Modal
        isOpen={confirmAssignOpen}
        onClose={() => setConfirmAssignOpen(false)}
        title="Confirm Investigator Assignment"
        description={`Assign ${claim.claim_number} to the selected investigator?`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmAssignOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="gold"
              loading={isAssigning}
              onClick={() => void handleConfirmAssign()}
            >
              Confirm Assignment
            </Button>
          </>
        }
      >
        <p className="text-sm text-ink-secondary">
          Priority: <strong>{assignPriority}</strong>. This action will notify the investigator and record an audit event.
        </p>
      </Modal>
      <FloatingCopilotAssistant claimId={claim.id} claimNumber={claim.claim_number} />
    </PageTransition>
  );
}
