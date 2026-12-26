import type { AuthUser } from "./auth";

export type DashboardDateRange = "7d" | "30d" | "90d" | "all";

export interface AdminKpis {
  total_claims: number;
  claims_under_investigation: number;
  high_critical_risk_claims: number;
  investigations_in_progress: number;
  total_detection_signals: number;
  total_billed_amount: string;
}

export interface RiskDistributionPoint {
  category: "Low" | "Medium" | "High" | "Critical";
  count: number;
}

export interface DetectionOverviewPoint {
  engine: "rule" | "ml" | "anomaly" | "graph";
  count: number;
}

export interface ClaimTrendPoint {
  date: string;
  claims: number;
  flagged: number;
}

export interface InvestigationWorkloadPoint {
  status: string;
  count: number;
}

export interface AuditLogEntry {
  id: number;
  actor_id: number | null;
  actor_role: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown> | string | null;
  ip_address: string | null;
  created_at: string | null;
}

export interface AdminNotificationItem {
  id: number;
  notification_type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string | null;
}

export interface AdminDashboardResponse {
  status: string;
  range: DashboardDateRange;
  kpis: AdminKpis;
  risk_distribution: RiskDistributionPoint[];
  detection_overview: DetectionOverviewPoint[];
  claim_trends: ClaimTrendPoint[];
  investigation_workload: InvestigationWorkloadPoint[];
  recent_system_activity: AuditLogEntry[];
  notifications: AdminNotificationItem[];
}

export interface AdminUsersResponse {
  status: string;
  users: AuthUser[];
}

export interface AdminAuditLogsResponse {
  status: string;
  audit_logs: AuditLogEntry[];
}
