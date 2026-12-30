import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AssignedRiskChart,
  InvestigationProgressChart
} from "../components/investigator/InvestigatorCharts";
import { InvestigatorPersonalAnalyticsSection } from "../components/analytics/InvestigatorPersonalAnalyticsSection";
import { PredictiveIntelligencePanel } from "../components/analytics/PredictiveIntelligencePanel";
import { PageTransition, RevealCard } from "../components/motion";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Modal,
  PageHeader,
  SectionHeader,
  Skeleton
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import {
  InvestigatorLayout,
  type InvestigatorModuleId
} from "../layouts/InvestigatorLayout";
import { ApiError } from "../services/api";
import { fetchInvestigatorDashboard } from "../services/investigatorService";
import type {
  AssignedQueueItem,
  InvestigatorDashboardResponse
} from "../types/investigator";

function riskBadgeVariant(category: AssignedQueueItem["risk_category"]) {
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

function priorityBadgeVariant(priority: AssignedQueueItem["priority"]) {
  switch (priority) {
    case "critical":
      return "danger" as const;
    case "high":
      return "high" as const;
    case "medium":
      return "warning" as const;
    default:
      return "neutral" as const;
  }
}

export function InvestigatorDashboardPage() {
  const { token, user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialModule =
    (searchParams.get("module") as InvestigatorModuleId) || "overview";
  const [activeModule, setActiveModule] =
    useState<InvestigatorModuleId>(initialModule);

  useEffect(() => {
    const paramMod = searchParams.get("module") as InvestigatorModuleId | null;
    if (paramMod && paramMod !== activeModule) {
      setActiveModule(paramMod);
    }
  }, [activeModule, searchParams]);

  const handleSelectModule = (mod: InvestigatorModuleId) => {
    setActiveModule(mod);
    setSearchParams(mod === "overview" ? {} : { module: mod });
  };
  const [dashboard, setDashboard] =
    useState<InvestigatorDashboardResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [selectedCase, setSelectedCase] = useState<AssignedQueueItem | null>(
    null
  );

  const loadDashboard = useCallback(async () => {
    if (!token) return;
    setIsLoading(true);
    setErrorMessage(null);

    try {
      const data = await fetchInvestigatorDashboard(token);
      setDashboard(data);
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError
          ? err.message
          : "Unable to load Investigator Command Centre."
      );
    } finally {
      setIsLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const kpis = dashboard?.kpis;

  const kpiCards = [
    {
      label: "Total Assigned Claims",
      value: kpis ? String(kpis.total_assigned_claims) : "0",
      badge: "Assigned Queue",
      variant: "blue" as const
    },
    {
      label: "Pending Investigations",
      value: kpis ? String(kpis.pending_investigations) : "0",
      badge: "Awaiting Triage",
      variant: "warning" as const
    },
    {
      label: "Active Investigations",
      value: kpis ? String(kpis.active_investigations) : "0",
      badge: "In Progress",
      variant: "gold" as const
    },
    {
      label: "High-Risk Assigned",
      value: kpis ? String(kpis.high_risk_assigned_claims) : "0",
      badge: "High Priority",
      variant: "high" as const
    },
    {
      label: "Critical-Risk Assigned",
      value: kpis ? String(kpis.critical_risk_assigned_claims) : "0",
      badge: "Urgent Review",
      variant: "danger" as const
    },
    {
      label: "Completed Investigations",
      value: kpis ? String(kpis.completed_investigations) : "0",
      badge: "Closed Cases",
      variant: "success" as const
    }
  ];

  const renderQueueTable = () => (
    <Card className="space-y-4">
      <SectionHeader
        title="Assigned Investigation Queue"
        description="Hospitalization claims assigned to you, ordered by investigation priority."
      />
      {!dashboard || dashboard.assigned_queue.length === 0 ? (
        <EmptyState
          title="No Assigned Claims Yet"
          description="Claims assigned to your investigator account will appear here once ingested and routed."
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line-subtle text-xs uppercase text-ink-muted">
              <tr>
                <th className="py-2.5 pr-4">Claim #</th>
                <th className="py-2.5 pr-4">Diagnosis</th>
                <th className="py-2.5 pr-4">LOS</th>
                <th className="py-2.5 pr-4">Billed</th>
                <th className="py-2.5 pr-4">Priority</th>
                <th className="py-2.5 pr-4">Risk</th>
                <th className="py-2.5 pr-4">Status</th>
                <th className="py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line-subtle">
              {dashboard.assigned_queue.map((item) => (
                <tr key={item.investigation_id}>
                  <td className="py-3 pr-4 font-semibold text-navy-900">
                    {item.claim_number}
                  </td>
                  <td className="py-3 pr-4 text-ink-secondary">
                    {item.primary_diagnosis_code}
                  </td>
                  <td className="py-3 pr-4 text-ink-secondary">
                    {item.length_of_stay_days}d
                  </td>
                  <td className="py-3 pr-4 font-medium text-navy-900">
                    ${Number(item.total_billed_amount).toLocaleString("en-US", {
                      minimumFractionDigits: 2,
                      maximumFractionDigits: 2
                    })}
                  </td>
                  <td className="py-3 pr-4">
                    <Badge variant={priorityBadgeVariant(item.priority)}>
                      {item.priority}
                    </Badge>
                  </td>
                  <td className="py-3 pr-4">
                    <Badge variant={riskBadgeVariant(item.risk_category)}>
                      {item.risk_category ?? "Unassessed"}
                    </Badge>
                  </td>
                  <td className="py-3 pr-4 text-xs font-medium text-ink-secondary">
                    {item.investigation_status}
                  </td>
                  <td className="py-3 text-right">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => setSelectedCase(item)}
                    >
                      Quick Inspect
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );

  const renderOverview = () => (
    <div className="space-y-6">
      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <Card key={idx}>
              <Skeleton variant="text" className="w-1/2" />
              <Skeleton variant="rect" className="mt-3 h-8 w-24" />
            </Card>
          ))}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {kpiCards.map((item, idx) => (
            <RevealCard key={item.label} delay={idx * 0.03}>
              <Card className="flex flex-col justify-between gap-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs font-medium uppercase tracking-wider text-ink-muted">
                    {item.label}
                  </p>
                  <Badge variant={item.variant}>{item.badge}</Badge>
                </div>
                <p className="font-heading text-2xl sm:text-3xl font-bold text-navy-900">
                  {item.value}
                </p>
              </Card>
            </RevealCard>
          ))}
        </div>
      )}

      {renderQueueTable()}

      <div className="grid gap-6 lg:grid-cols-2">
        <InvestigationProgressChart
          data={dashboard?.investigation_progress ?? []}
        />
        <AssignedRiskChart data={dashboard?.risk_breakdown ?? []} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <SectionHeader
            title="Recent Investigation Activity"
            description="Latest updates across your assigned investigations."
          />
          {!dashboard || dashboard.recent_activity.length === 0 ? (
            <EmptyState
              title="No Recent Investigation Activity"
              description="Notes, evidence additions, and status updates on your assigned cases will appear here."
            />
          ) : (
            <ul className="divide-y divide-line-subtle">
              {dashboard.recent_activity.map((act) => (
                <li key={act.id} className="py-3 flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-navy-900">
                      {act.activity_type}
                    </p>
                    <p className="text-xs text-ink-secondary">{act.description}</p>
                  </div>
                  <Badge variant="neutral">Case #{act.investigation_id}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="space-y-4">
          <SectionHeader
            title="Notifications"
            description="Case assignments and priority alerts."
          />
          {!dashboard || dashboard.notifications.length === 0 ? (
            <EmptyState
              title="No Unread Notifications"
              description="New claim assignments and escalation responses will appear here."
            />
          ) : (
            <ul className="divide-y divide-line-subtle">
              {dashboard.notifications.map((notif) => (
                <li key={notif.id} className="py-3 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-medium text-navy-900">{notif.title}</p>
                    <Badge variant={notif.is_read ? "neutral" : "gold"}>
                      {notif.is_read ? "Read" : "New"}
                    </Badge>
                  </div>
                  <p className="text-xs text-ink-secondary">{notif.message}</p>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <PredictiveIntelligencePanel />
    </div>
  );

  const renderSubModule = () => {
    switch (activeModule) {
      case "overview":
        return renderOverview();
      case "assigned-claims":
      case "investigations":
        return renderQueueTable();
      case "evidence-review":
        return (
          <Card className="space-y-4">
            <SectionHeader
              title="Evidence Review & Case Intelligence"
              description="Open an assigned investigation case to review evidence, findings, and cross-claim correlations."
              actions={
                <Link
                  to="/investigations"
                  className="inline-flex items-center justify-center rounded-lg bg-navy-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-800 transition-colors"
                >
                  All Investigations
                </Link>
              }
            />
            {(dashboard?.assigned_queue ?? []).length === 0 ? (
              <EmptyState
                title="No Assigned Investigations"
                description="Assigned investigations for evidence review will appear here."
              />
            ) : (
              <div className="divide-y divide-line-subtle text-sm">
                {(dashboard?.assigned_queue ?? []).map((item) => (
                  <div key={item.investigation_id} className="py-3 flex items-center justify-between gap-3">
                    <div>
                      <p className="font-semibold text-navy-900">{item.claim_number}</p>
                      <p className="text-xs text-ink-secondary">
                        Status: {item.investigation_status} • Priority: {item.priority}
                      </p>
                    </div>
                    <Link
                      to={`/investigations/${item.investigation_id}`}
                      className="text-xs font-semibold text-blue-700 hover:underline"
                    >
                      Open Evidence Workspace
                    </Link>
                  </div>
                ))}
              </div>
            )}
          </Card>
        );
      case "documents":
        return (
          <Card className="space-y-4">
            <SectionHeader
              title="Claim Document Intelligence"
              description="Access OCR extraction, AI field verification, and cross-document inconsistency checks per assigned claim."
              actions={
                <Link
                  to="/claims"
                  className="inline-flex items-center justify-center rounded-lg bg-navy-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-800 transition-colors"
                >
                  View Assigned Claims
                </Link>
              }
            />
            {(dashboard?.assigned_queue ?? []).length === 0 ? (
              <EmptyState
                title="No Assigned Claims"
                description="Claims assigned to you will appear here for document review."
              />
            ) : (
              <div className="divide-y divide-line-subtle text-sm">
                {(dashboard?.assigned_queue ?? []).map((item) => (
                  <div key={item.claim_id} className="py-3 flex items-center justify-between gap-3">
                    <span className="font-semibold text-navy-900">{item.claim_number}</span>
                    <Link
                      to={`/claims/${item.claim_id}`}
                      className="text-xs font-semibold text-blue-700 hover:underline"
                    >
                      Open Claim Documents
                    </Link>
                  </div>
                ))}
              </div>
            )}
          </Card>
        );
      case "network-explorer":
        return (
          <Card className="space-y-3">
            <SectionHeader
              title="Fraud Network Explorer"
              description="Inspect Cytoscape.js patient-provider-hospital-claim relationships and suspicious network clusters."
              actions={
                <Link
                  to="/network"
                  className="inline-flex items-center justify-center rounded-lg bg-navy-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-800 transition-colors"
                >
                  Open Network Explorer
                </Link>
              }
            />
            <p className="text-xs text-ink-secondary">
              Network visualizations are scoped to relationships authorized for your investigator account.
            </p>
          </Card>
        );
      case "ai-copilot":
        return (
          <Card className="space-y-4">
            <SectionHeader
              title="AI Investigation Copilot"
              description="TruClaim's claim-scoped AI Copilot is embedded in each Claim Investigation Workspace to ensure strict evidence grounding."
            />
            {(dashboard?.assigned_queue ?? []).length === 0 ? (
              <EmptyState
                title="No Assigned Claims for Copilot"
                description="Once a claim is assigned to you, open its workspace to launch the AI Copilot."
              />
            ) : (
              <div className="divide-y divide-line-subtle text-sm">
                {(dashboard?.assigned_queue ?? []).map((item) => (
                  <div key={item.claim_id} className="py-3 flex items-center justify-between gap-3">
                    <span className="font-semibold text-navy-900">{item.claim_number}</span>
                    <Link
                      to={`/claims/${item.claim_id}`}
                      className="text-xs font-semibold text-blue-700 hover:underline"
                    >
                      Launch Claim Copilot
                    </Link>
                  </div>
                ))}
              </div>
            )}
          </Card>
        );
      case "my-reports":
        return (
          <Card className="space-y-3">
            <SectionHeader
              title="Reporting & Export Centre"
              description="Generate, preview, and export authorized PDF, CSV, and XLSX investigation and claim reports."
              actions={
                <Link
                  to="/reports"
                  className="inline-flex items-center justify-center rounded-lg bg-navy-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-800 transition-colors"
                >
                  Open Reporting Centre
                </Link>
              }
            />
            <p className="text-xs text-ink-secondary">
              All generated reports enforce role-based data scoping and formula-injection protections.
            </p>
          </Card>
        );
      case "profile-settings":
        return (
          <Card className="space-y-3">
            <SectionHeader
              title="Investigator Profile"
              description="Authenticated session details."
            />
            <div className="text-sm space-y-1">
              <p>
                <span className="font-medium text-navy-900">Name:</span>{" "}
                {user?.full_name}
              </p>
              <p>
                <span className="font-medium text-navy-900">Email:</span>{" "}
                {user?.email}
              </p>
              <p>
                <span className="font-medium text-navy-900">Role:</span>{" "}
                {user?.role}
              </p>
            </div>
          </Card>
        );
    }
  };

  return (
    <InvestigatorLayout
      activeModule={activeModule}
      onSelectModule={handleSelectModule}
    >
      <PageTransition className="space-y-6">
        <PageHeader
          eyebrow="Unified Investigator Command Centre"
          title={`Welcome, ${user?.full_name ?? "Investigator"}`}
          subtitle="Review your assigned hospitalization claims, track investigation progress, and monitor risk priorities."
          actions={
            <div className="flex flex-wrap items-center gap-2.5">
              <Link to="/claims">
                <Button variant="primary" size="md">
                  View Assigned Claims
                </Button>
              </Link>
              <Button
                variant="secondary"
                size="md"
                onClick={() => void loadDashboard()}
                loading={isLoading}
              >
                Refresh Queue
              </Button>
            </div>
          }
        />

        {errorMessage && (
          <div
            role="alert"
            className="rounded-xl border border-status-danger-border bg-status-danger-bg p-4 flex flex-wrap items-center justify-between gap-3"
          >
            <p className="text-sm font-medium text-status-danger">
              {errorMessage}
            </p>
            <Button
              size="sm"
              variant="danger"
              onClick={() => void loadDashboard()}
            >
              Retry
            </Button>
          </div>
        )}

        {renderSubModule()}
        <InvestigatorPersonalAnalyticsSection />

        <Modal
          isOpen={selectedCase !== null}
          onClose={() => setSelectedCase(null)}
          title={
            selectedCase
              ? `Claim ${selectedCase.claim_number}`
              : "Claim Summary"
          }
          description="Assignment summary (full Claim Investigation Workspace arrives in Phase 15)."
          footer={
            <Button variant="primary" onClick={() => setSelectedCase(null)}>
              Close
            </Button>
          }
        >
          {selectedCase && (
            <div className="space-y-2 text-sm">
              <p>
                <span className="font-medium text-navy-900">Primary Diagnosis:</span>{" "}
                {selectedCase.primary_diagnosis_code}
              </p>
              <p>
                <span className="font-medium text-navy-900">Length of Stay:</span>{" "}
                {selectedCase.length_of_stay_days} days
              </p>
              <p>
                <span className="font-medium text-navy-900">Total Billed:</span> $
                {selectedCase.total_billed_amount}
              </p>
              <p>
                <span className="font-medium text-navy-900">Investigation Status:</span>{" "}
                {selectedCase.investigation_status}
              </p>
            </div>
          )}
        </Modal>
      </PageTransition>
    </InvestigatorLayout>
  );
}
