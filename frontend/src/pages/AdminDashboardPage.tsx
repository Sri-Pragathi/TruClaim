import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  ClaimTrendsChart,
  DetectionOverviewChart,
  InvestigationWorkloadChart,
  RiskDistributionChart
} from "../components/admin/AdminCharts";
import { UnifiedIntelligenceSection } from "../components/analytics/UnifiedIntelligenceSection";
import { PredictiveIntelligencePanel } from "../components/analytics/PredictiveIntelligencePanel";
import { SystemAdminPanel } from "../components/admin/SystemAdminPanel";
import { PageTransition, RevealCard } from "../components/motion";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  SectionHeader,
  Select,
  Skeleton,
  StatusIndicator
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { AdminLayout, type AdminModuleId } from "../layouts/AdminLayout";
import {
  fetchAdminAuditLogs,
  fetchAdminDashboard,
  fetchAdminUsers,
  updateAdminUserRole,
  updateAdminUserStatus
} from "../services/adminService";
import { ApiError } from "../services/api";
import type {
  AdminDashboardResponse,
  AuditLogEntry,
  DashboardDateRange
} from "../types/admin";
import type { AuthUser } from "../types/auth";

export function AdminDashboardPage() {
  const { token, user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialModule = (searchParams.get("module") as AdminModuleId) || "overview";
  const [activeModule, setActiveModule] = useState<AdminModuleId>(initialModule);
  const [dateRange, setDateRange] = useState<DashboardDateRange>("30d");

  useEffect(() => {
    const paramMod = searchParams.get("module") as AdminModuleId | null;
    if (paramMod && paramMod !== activeModule) {
      setActiveModule(paramMod);
    }
  }, [activeModule, searchParams]);

  const handleSelectModule = (mod: AdminModuleId) => {
    setActiveModule(mod);
    setSearchParams(mod === "overview" ? {} : { module: mod });
  };

  const [dashboard, setDashboard] = useState<AdminDashboardResponse | null>(null);
  const [usersList, setUsersList] = useState<AuthUser[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);

  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [userActionBusyId, setUserActionBusyId] = useState<number | null>(null);
  const [userActionError, setUserActionError] = useState<string | null>(null);
  const [userActionNotice, setUserActionNotice] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    if (!token) return;
    setIsLoading(true);
    setErrorMessage(null);

    try {
      const data = await fetchAdminDashboard(token, dateRange);
      setDashboard(data);
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError
          ? err.message
          : "Unable to load Admin Dashboard analytics."
      );
    } finally {
      setIsLoading(false);
    }
  }, [token, dateRange]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    if (!token) return;
    if (activeModule === "user-management") {
      void fetchAdminUsers(token)
        .then((res) => setUsersList(res.users))
        .catch(() => {});
    } else if (activeModule === "audit-logs") {
      void fetchAdminAuditLogs(token)
        .then((res) => setAuditLogs(res.audit_logs))
        .catch(() => {});
    }
  }, [token, activeModule]);

  const kpis = dashboard?.kpis;

  const kpiCards = [
    {
      label: "Total Hospitalization Claims",
      value: kpis ? String(kpis.total_claims) : "0",
      badge: "Inpatient Scope",
      variant: "blue" as const
    },
    {
      label: "Claims Under Investigation",
      value: kpis ? String(kpis.claims_under_investigation) : "0",
      badge: "Active Queue",
      variant: "gold" as const
    },
    {
      label: "High & Critical Risk Claims",
      value: kpis ? String(kpis.high_critical_risk_claims) : "0",
      badge: "Priority Review",
      variant: "danger" as const
    },
    {
      label: "Investigations In Progress",
      value: kpis ? String(kpis.investigations_in_progress) : "0",
      badge: "Casework",
      variant: "warning" as const
    },
    {
      label: "Detection Signals",
      value: kpis ? String(kpis.total_detection_signals) : "0",
      badge: "4-Engine Hybrid",
      variant: "navy" as const
    },
    {
      label: "Total Billed Volume",
      value: kpis ? `$${Number(kpis.total_billed_amount).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : "$0.00",
      badge: "Hospitalization",
      variant: "neutral" as const
    }
  ];

  const renderOverview = () => (
    <div className="space-y-6">
      {/* KPI Summary Grid */}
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

      {/* Balanced Analytics Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <ClaimTrendsChart data={dashboard?.claim_trends ?? []} />
        <RiskDistributionChart data={dashboard?.risk_distribution ?? []} />
        <DetectionOverviewChart data={dashboard?.detection_overview ?? []} />
        <InvestigationWorkloadChart
          data={dashboard?.investigation_workload ?? []}
        />
      </div>

      {/* Recent System Activity & Notifications */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <SectionHeader
            title="Recent System Activity"
            description="Latest recorded administrative and security events."
          />
          {!dashboard || dashboard.recent_system_activity.length === 0 ? (
            <EmptyState
              title="No System Activity Recorded"
              description="Audit events from logins, RBAC checks, and user updates will appear here."
            />
          ) : (
            <ul className="divide-y divide-line-subtle">
              {dashboard.recent_system_activity.map((entry) => (
                <li key={entry.id} className="py-3 flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-navy-900 truncate">
                      {entry.action}
                    </p>
                    <p className="text-xs text-ink-secondary">
                      {entry.resource_type}
                      {entry.resource_id ? ` #${entry.resource_id}` : ""} •{" "}
                      {entry.actor_role ?? "system"}
                    </p>
                  </div>
                  <Badge variant="neutral">
                    {entry.created_at
                      ? new Date(entry.created_at).toLocaleDateString()
                      : "—"}
                  </Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="space-y-4">
          <SectionHeader
            title="Notifications"
            description="Administrative alerts and escalation notices."
          />
          {!dashboard || dashboard.notifications.length === 0 ? (
            <EmptyState
              title="No Unread Notifications"
              description="Escalations and high-risk claim alerts for administrators will appear here."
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
    </div>
  );

  const renderSubModule = () => {
    switch (activeModule) {
      case "overview":
        return renderOverview();
      case "claims-analytics":
        return (
          <div className="space-y-6">
            <ClaimTrendsChart data={dashboard?.claim_trends ?? []} />
            <Card className="space-y-3">
              <SectionHeader
                title="Claims Management Workspace"
                description="Inspect, filter, create, edit, and assign hospitalization insurance claims."
                actions={
                  <Link
                    to="/claims"
                    className="inline-flex items-center justify-center rounded-lg bg-navy-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-800 transition-colors"
                  >
                    Open Claims Management
                  </Link>
                }
              />
              <p className="text-xs text-ink-secondary">
                Total claims in database:{" "}
                <strong>{dashboard?.kpis.total_claims ?? 0}</strong> • Under
                investigation:{" "}
                <strong>{dashboard?.kpis.claims_under_investigation ?? 0}</strong>
              </p>
            </Card>
          </div>
        );
      case "risk-distribution":
        return <RiskDistributionChart data={dashboard?.risk_distribution ?? []} />;
      case "investigation-monitoring":
        return (
          <InvestigationWorkloadChart
            data={dashboard?.investigation_workload ?? []}
          />
        );
      case "ai-insights":
        return (
          <div className="space-y-6">
            <DetectionOverviewChart data={dashboard?.detection_overview ?? []} />
            <PredictiveIntelligencePanel />
          </div>
        );
      case "user-management":
        return (
          <Card className="space-y-4">
            <SectionHeader
              title="User Accounts"
              description="Manage administrator and investigator accounts, roles, and active status."
            />
            {userActionNotice && (
              <div role="status" className="rounded-lg border border-status-success-border bg-status-success-bg px-3.5 py-2 text-xs text-status-success">
                {userActionNotice}
              </div>
            )}
            {userActionError && (
              <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-2 text-xs text-red-800">
                {userActionError}
              </div>
            )}
            {usersList.length === 0 ? (
              <EmptyState
                title="No Users Loaded"
                description="User account records will appear here."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-line-subtle text-xs uppercase text-ink-muted">
                    <tr>
                      <th className="py-2.5 pr-4">Name</th>
                      <th className="py-2.5 pr-4">Email</th>
                      <th className="py-2.5 pr-4">Role</th>
                      <th className="py-2.5 pr-4">Status</th>
                      <th className="py-2.5 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line-subtle">
                    {usersList.map((u) => {
                      const isSelf = user?.id === u.id;
                      const isBusy = userActionBusyId === u.id;
                      return (
                        <tr key={u.id}>
                          <td className="py-2.5 pr-4 font-medium text-navy-900">
                            {u.full_name}
                          </td>
                          <td className="py-2.5 pr-4 text-ink-secondary">{u.email}</td>
                          <td className="py-2.5 pr-4">
                            <Badge variant={u.role === "admin" ? "navy" : "gold"}>
                              {u.role}
                            </Badge>
                          </td>
                          <td className="py-2.5 pr-4">
                            <StatusIndicator
                              status={u.is_active ? "connected" : "inactive"}
                              label={u.is_active ? "Active" : "Inactive"}
                            />
                          </td>
                          <td className="py-2.5 text-right space-x-2">
                            <Button
                              size="sm"
                              variant="secondary"
                              disabled={isSelf || isBusy}
                              onClick={async () => {
                                if (!token) return;
                                setUserActionBusyId(u.id);
                                setUserActionError(null);
                                setUserActionNotice(null);
                                try {
                                  const nextRole = u.role === "admin" ? "investigator" : "admin";
                                  const res = await updateAdminUserRole(token, u.id, nextRole);
                                  setUsersList((prev) =>
                                    prev.map((row) => (row.id === u.id ? res.user : row))
                                  );
                                  setUserActionNotice(`Updated ${u.email} role to ${nextRole}.`);
                                } catch (err) {
                                  setUserActionError(
                                    err instanceof Error ? err.message : "Failed to update role."
                                  );
                                } finally {
                                  setUserActionBusyId(null);
                                }
                              }}
                            >
                              {u.role === "admin" ? "Set Investigator" : "Set Admin"}
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              disabled={isSelf || isBusy}
                              onClick={async () => {
                                if (!token) return;
                                setUserActionBusyId(u.id);
                                setUserActionError(null);
                                setUserActionNotice(null);
                                try {
                                  const res = await updateAdminUserStatus(token, u.id, !u.is_active);
                                  setUsersList((prev) =>
                                    prev.map((row) => (row.id === u.id ? res.user : row))
                                  );
                                  setUserActionNotice(
                                    `${u.email} is now ${res.user.is_active ? "active" : "inactive"}.`
                                  );
                                } catch (err) {
                                  setUserActionError(
                                    err instanceof Error ? err.message : "Failed to update status."
                                  );
                                } finally {
                                  setUserActionBusyId(null);
                                }
                              }}
                            >
                              {u.is_active ? "Deactivate" : "Activate"}
                            </Button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        );
      case "system-activity":
      case "audit-logs": {
        const logs =
          activeModule === "audit-logs"
            ? auditLogs
            : (dashboard?.recent_system_activity ?? []);
        return (
          <Card className="space-y-4">
            <SectionHeader
              title="Audit Logs"
              description="Immutable trail of administrative and security events."
            />
            {logs.length === 0 ? (
              <EmptyState
                title="No Audit Events"
                description="Security and administrative audit logs will appear here."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-line-subtle text-xs uppercase text-ink-muted">
                    <tr>
                      <th className="py-2.5 pr-4">Action</th>
                      <th className="py-2.5 pr-4">Resource</th>
                      <th className="py-2.5 pr-4">Actor Role</th>
                      <th className="py-2.5">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line-subtle">
                    {logs.map((log) => (
                      <tr key={log.id}>
                        <td className="py-2.5 pr-4 font-medium text-navy-900">
                          {log.action}
                        </td>
                        <td className="py-2.5 pr-4 text-ink-secondary">
                          {log.resource_type}
                          {log.resource_id ? ` #${log.resource_id}` : ""}
                        </td>
                        <td className="py-2.5 pr-4">
                          <Badge variant="neutral">{log.actor_role ?? "system"}</Badge>
                        </td>
                        <td className="py-2.5 text-xs text-ink-muted">
                          {log.created_at ?? "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        );
      }
      case "settings":
        return <SystemAdminPanel />;
    }
  };

  return (
    <AdminLayout activeModule={activeModule} onSelectModule={handleSelectModule}>
      <PageTransition className="space-y-6">
        <PageHeader
          eyebrow="Intelligence. Integrity. Trust."
          title={`Welcome, ${user?.full_name ?? "Administrator"}`}
          subtitle="Hospitalization FWA operations, risk distribution, and audit monitoring."
          actions={
            <div className="flex flex-wrap items-center gap-2.5">
              <Link to="/claims">
                <Button variant="gold" size="md">
                  Manage Claims
                </Button>
              </Link>
              <Select
                aria-label="Date range filter"
                value={dateRange}
                onChange={(e) => setDateRange(e.target.value as DashboardDateRange)}
                options={[
                  { value: "7d", label: "Last 7 days" },
                  { value: "30d", label: "Last 30 days" },
                  { value: "90d", label: "Last 90 days" },
                  { value: "all", label: "All time" }
                ]}
              />
              <Button
                variant="secondary"
                size="md"
                onClick={() => void loadDashboard()}
                loading={isLoading}
              >
                Refresh
              </Button>
            </div>
          }
        />

        {errorMessage && (
          <div
            role="alert"
            className="rounded-xl border border-status-danger-border bg-status-danger-bg p-4 flex flex-wrap items-center justify-between gap-3"
          >
            <p className="text-sm font-medium text-status-danger">{errorMessage}</p>
            <Button size="sm" variant="danger" onClick={() => void loadDashboard()}>
              Retry
            </Button>
          </div>
        )}

        {renderSubModule()}
        <UnifiedIntelligenceSection />
      </PageTransition>
    </AdminLayout>
  );
}
