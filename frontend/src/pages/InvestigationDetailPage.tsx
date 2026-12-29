import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { CaseIntelligenceWorkspace } from "../components/investigations/CaseIntelligenceWorkspace";
import {
  Badge,
  Button,
  Card,
  Input,
  LoadingSpinner,
  PageHeader,
  SectionHeader,
  Select,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import {
  addInvestigationNote,
  createInvestigationFinding,
  fetchInvestigationDetail,
  fetchInvestigationReport,
  registerInvestigationEvidence,
  reviewInvestigationEvidence,
  reviewInvestigationFinding,
  updateInvestigationStatus,
} from "../services/investigationService";
import type {
  InvestigationDetailResponse,
  InvestigationReportData,
} from "../types/investigation";

export function InvestigationDetailPage() {
  const { invId } = useParams<{ invId: string }>();
  const numericInvId = Number(invId);
  const { token, user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [detail, setDetail] = useState<InvestigationDetailResponse | null>(null);
  const [report, setReport] = useState<InvestigationReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [nextStatus, setNextStatus] = useState("in_progress");
  const [statusReason, setStatusReason] = useState("");
  const [completionSummary, setCompletionSummary] = useState("");

  const [evTitle, setEvTitle] = useState("");
  const [evSummary, setEvSummary] = useState("");
  const [evType, setEvType] = useState("documentary");

  const [findingTitle, setFindingTitle] = useState("");
  const [findingRationale, setFindingRationale] = useState("");
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string>("");

  const [noteContent, setNoteContent] = useState("");

  const load = useCallback(async () => {
    if (!token || !numericInvId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchInvestigationDetail(token, numericInvId);
      setDetail(data);
      if (data.evidence.length > 0) {
        const firstId = String(data.evidence[0]!.id);
        setSelectedEvidenceId((prev) => prev || firstId);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load investigation.");
    } finally {
      setLoading(false);
    }
  }, [token, numericInvId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleStatusChange = async () => {
    if (!token || !numericInvId) return;
    setError(null);
    setNotice(null);
    try {
      await updateInvestigationStatus(
        token,
        numericInvId,
        nextStatus,
        statusReason || undefined,
        completionSummary || undefined
      );
      setStatusReason("");
      setNotice(`Investigation moved to '${nextStatus}'.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Status transition failed.");
    }
  };

  const handleRegisterEvidence = async () => {
    if (!token || !numericInvId) return;
    setError(null);
    try {
      await registerInvestigationEvidence(token, numericInvId, {
        evidence_type: evType,
        title: evTitle,
        summary: evSummary,
      });
      setEvTitle("");
      setEvSummary("");
      setNotice("Evidence registered (status: collected).");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evidence registration failed.");
    }
  };

  const handleReviewEvidence = async (
    evId: number,
    status: "verified" | "rejected"
  ) => {
    if (!token || !numericInvId) return;
    setError(null);
    try {
      await reviewInvestigationEvidence(
        token,
        numericInvId,
        evId,
        status,
        `Reviewed as ${status}`
      );
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evidence review failed.");
    }
  };

  const handleCreateFinding = async () => {
    if (!token || !numericInvId || !selectedEvidenceId) return;
    setError(null);
    try {
      await createInvestigationFinding(token, numericInvId, {
        title: findingTitle,
        finding_category: "billing_anomaly",
        severity: "High",
        disposition: "substantiated_concern",
        rationale: findingRationale,
        supporting_evidence_ids: [Number(selectedEvidenceId)],
        submit_for_review: true,
      });
      setFindingTitle("");
      setFindingRationale("");
      setNotice("Finding submitted for review.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Finding creation failed.");
    }
  };

  const handleReviewFinding = async (
    findingId: number,
    status: "confirmed" | "dismissed"
  ) => {
    if (!token || !numericInvId) return;
    setError(null);
    try {
      await reviewInvestigationFinding(
        token,
        numericInvId,
        findingId,
        status,
        `Admin ${status} finding`
      );
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Finding review failed.");
    }
  };

  const handleAddNote = async () => {
    if (!token || !numericInvId || !noteContent.trim()) return;
    setError(null);
    try {
      await addInvestigationNote(token, numericInvId, noteContent);
      setNoteContent("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add note.");
    }
  };

  const handlePreviewReport = async () => {
    if (!token || !numericInvId) return;
    setError(null);
    try {
      const rep = await fetchInvestigationReport(token, numericInvId);
      setReport(rep);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report.");
    }
  };

  if (loading) {
    return (
      <Card className="flex justify-center py-16">
        <LoadingSpinner label="Loading investigation workspace..." />
      </Card>
    );
  }

  if (!detail) {
    return (
      <Card>
        <p className="text-sm text-red-700">{error ?? "Investigation not found."}</p>
      </Card>
    );
  }

  const inv = detail.investigation;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Investigation #${inv.id} — ${inv.claim_number ?? `Claim #${inv.claim_id}`}`}
        subtitle={`Status: ${inv.status} · Priority: ${inv.priority} · Assignee: ${inv.assigned_investigator?.full_name ?? "Unassigned"}`}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="gold" onClick={() => void handlePreviewReport()}>
              Preview Report
            </Button>
            <Link to={`/claims/${inv.claim_id}`}>
              <Button type="button" variant="secondary">
                Open Claim Details
              </Button>
            </Link>
          </div>
        }
      />

      {notice && (
        <div role="status" className="rounded-xl border border-gold-400/50 bg-amber-50 px-4 py-2.5 text-sm text-navy-900">
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-800">
          {error}
        </div>
      )}

      {/* Lifecycle Transition */}
      <Card className="space-y-3">
        <SectionHeader title="Workflow Lifecycle" description="Enforces validated transitions and completion summary requirements." />
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <Select
            label="Next Status"
            value={nextStatus}
            onChange={(e) => setNextStatus(e.target.value)}
            options={[
              { value: "in_progress", label: "In Progress" },
              { value: "pending_evidence", label: "Pending Evidence" },
              { value: "under_review", label: "Under Review" },
              { value: "completed", label: "Completed" },
              { value: "closed", label: "Closed" },
            ]}
          />
          <Input
            label="Transition Reason"
            value={statusReason}
            onChange={(e) => setStatusReason(e.target.value)}
            placeholder="Reason for transition"
          />
          <Input
            label="Completion Summary (for Completed/Closed)"
            value={completionSummary}
            onChange={(e) => setCompletionSummary(e.target.value)}
            placeholder="Summary of conclusion"
          />
          <div className="flex items-end">
            <Button type="button" variant="primary" onClick={() => void handleStatusChange()}>
              Update Status
            </Button>
          </div>
        </div>
      </Card>

      {/* Evidence Register */}
      <Card className="space-y-4">
        <SectionHeader title={`Evidence Register (${detail.evidence.length})`} />
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <Select
            label="Evidence Type"
            value={evType}
            onChange={(e) => setEvType(e.target.value)}
            options={[
              { value: "documentary", label: "Documentary" },
              { value: "billing", label: "Billing Record" },
              { value: "clinical", label: "Clinical Note" },
            ]}
          />
          <Input label="Evidence Title" value={evTitle} onChange={(e) => setEvTitle(e.target.value)} />
          <Input label="Summary" value={evSummary} onChange={(e) => setEvSummary(e.target.value)} />
          <div className="flex items-end">
            <Button type="button" variant="primary" onClick={() => void handleRegisterEvidence()}>
              Register Evidence
            </Button>
          </div>
        </div>

        <ul className="divide-y divide-line-subtle text-sm">
          {detail.evidence.map((ev) => (
            <li key={ev.id} className="py-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-medium text-navy-900">
                  {ev.title} (v{ev.version})
                </p>
                <p className="text-xs text-ink-secondary">{ev.summary}</p>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant={ev.is_verified ? "success" : "neutral"}>{ev.evidence_status}</Badge>
                {ev.evidence_status !== "verified" && (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={() => void handleReviewEvidence(ev.id, "verified")}
                  >
                    Verify
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      </Card>

      {/* Findings */}
      <Card className="space-y-4">
        <SectionHeader title={`Investigation Findings (${detail.findings.length})`} />
        {detail.evidence.length > 0 && (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <Input
              label="Finding Title"
              value={findingTitle}
              onChange={(e) => setFindingTitle(e.target.value)}
            />
            <Input
              label="Rationale"
              value={findingRationale}
              onChange={(e) => setFindingRationale(e.target.value)}
            />
            <Select
              label="Supporting Evidence"
              value={selectedEvidenceId}
              onChange={(e) => setSelectedEvidenceId(e.target.value)}
              options={detail.evidence.map((e) => ({
                value: String(e.id),
                label: `#${e.id} ${e.title}`,
              }))}
            />
            <div className="flex items-end">
              <Button type="button" variant="gold" onClick={() => void handleCreateFinding()}>
                Submit Finding
              </Button>
            </div>
          </div>
        )}

        <ul className="divide-y divide-line-subtle text-sm">
          {detail.findings.map((f) => (
            <li key={f.id} className="py-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-medium text-navy-900">
                  {f.title} ({f.severity})
                </p>
                <p className="text-xs text-ink-secondary">{f.rationale}</p>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant="gold">{f.finding_status}</Badge>
                {isAdmin && f.finding_status !== "confirmed" && (
                  <Button
                    type="button"
                    size="sm"
                    variant="primary"
                    onClick={() => void handleReviewFinding(f.id, "confirmed")}
                  >
                    Confirm Finding
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      </Card>

      {/* Notes & Activity Timeline */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="space-y-3">
          <SectionHeader title={`Notes (${detail.notes.length})`} />
          <div className="flex gap-2">
            <Input
              label="Add Internal Note"
              value={noteContent}
              onChange={(e) => setNoteContent(e.target.value)}
              placeholder="Record investigation note..."
            />
            <div className="flex items-end">
              <Button type="button" variant="secondary" onClick={() => void handleAddNote()}>
                Add Note
              </Button>
            </div>
          </div>
          <ul className="space-y-2 text-xs">
            {detail.notes.map((n) => (
              <li key={n.id} className="rounded-lg border border-line-subtle bg-surface-muted p-2.5">
                <p className="font-semibold text-navy-900">
                  {n.author_name} · rev {n.revision_number}
                </p>
                <p className="mt-0.5 text-ink-primary">{n.content}</p>
              </li>
            ))}
          </ul>
        </Card>

        <Card className="space-y-3">
          <SectionHeader title={`Activity Timeline (${detail.activities.length})`} />
          <ul className="space-y-2 text-xs max-h-72 overflow-y-auto">
            {detail.activities.map((a) => (
              <li key={a.id} className="rounded-lg border border-line-subtle p-2.5">
                <div className="flex justify-between font-semibold text-navy-900">
                  <span>{a.activity_type}</span>
                  <span>{a.is_system_generated ? "System" : "Investigator"}</span>
                </div>
                <p className="text-ink-secondary">{a.description}</p>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {/* Report Preview */}
      {report && (
        <Card className="space-y-3">
          <SectionHeader
            title={`Investigation Report Preview — ${report.claim.claim_number}`}
            description={report.report_integrity_notice}
            actions={
              <Button type="button" size="sm" variant="secondary" onClick={() => window.print()}>
                Print Report
              </Button>
            }
          />
          <div className="grid grid-cols-2 gap-3 text-xs md:grid-cols-4">
            <div className="rounded-lg bg-surface-muted p-2.5">
              <span className="text-ink-muted">Verified Evidence</span>
              <p className="font-semibold text-navy-900">{report.verified_evidence.length}</p>
            </div>
            <div className="rounded-lg bg-surface-muted p-2.5">
              <span className="text-ink-muted">Formal Findings</span>
              <p className="font-semibold text-navy-900">{report.findings.length}</p>
            </div>
            <div className="rounded-lg bg-surface-muted p-2.5">
              <span className="text-ink-muted">Rule / ML Signals</span>
              <p className="font-semibold text-navy-900">
                {report.rule_detection_results.length} / {report.ml_anomaly_results.length}
              </p>
            </div>
            <div className="rounded-lg bg-surface-muted p-2.5">
              <span className="text-ink-muted">Graph Leads</span>
              <p className="font-semibold text-navy-900">{report.graph_analysis_findings.length}</p>
            </div>
          </div>
        </Card>
      )}

      <CaseIntelligenceWorkspace invId={numericInvId} />
    </div>
  );
}
