import { requestJson } from "./api";
import type {
  AdminAuditLogsResponse,
  AdminDashboardResponse,
  AdminUsersResponse,
  DashboardDateRange
} from "../types/admin";

export function fetchAdminDashboard(
  token: string,
  range: DashboardDateRange = "30d"
): Promise<AdminDashboardResponse> {
  return requestJson<AdminDashboardResponse>(`/admin/dashboard?range=${range}`, {
    method: "GET",
    token
  });
}

export function fetchAdminUsers(token: string): Promise<AdminUsersResponse> {
  return requestJson<AdminUsersResponse>("/admin/users", {
    method: "GET",
    token
  });
}

export function fetchAdminAuditLogs(
  token: string
): Promise<AdminAuditLogsResponse> {
  return requestJson<AdminAuditLogsResponse>("/admin/audit-logs", {
    method: "GET",
    token
  });
}
