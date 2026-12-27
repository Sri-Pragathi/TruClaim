import { ApiError, getApiBaseUrl, requestJson } from "./api";
import type {
  AuditIntelligenceItem,
  ManagedMLModelItem,
  ManagedRuleItem,
  RuleHistoryItem,
  SystemHealthResponse,
  SystemSettingItem,
} from "../types/systemAdmin";

export function fetchSystemHealth(token: string): Promise<SystemHealthResponse> {
  return requestJson("/admin/system-health", { method: "GET", token });
}

export function fetchManagedRules(
  token: string,
  params?: { search?: string; category?: string }
): Promise<{ items: ManagedRuleItem[] }> {
  const qs = new URLSearchParams();
  if (params?.search) qs.set("search", params.search);
  if (params?.category) qs.set("category", params.category);
  const query = qs.toString();
  return requestJson(`/admin/rules${query ? `?${query}` : ""}`, { method: "GET", token });
}

export function updateRuleConfig(
  token: string,
  ruleId: string,
  payload: { enabled?: boolean; thresholds?: Record<string, unknown>; reason?: string }
): Promise<unknown> {
  return requestJson(`/admin/rules/${encodeURIComponent(ruleId)}`, {
    method: "PATCH",
    token,
    body: payload,
  });
}

export function fetchRuleHistory(
  token: string,
  ruleId: string
): Promise<{ items: RuleHistoryItem[] }> {
  return requestJson(`/admin/rules/${encodeURIComponent(ruleId)}/history`, {
    method: "GET",
    token,
  });
}

export function rollbackRuleConfig(
  token: string,
  ruleId: string,
  target_version: number,
  reason?: string
): Promise<unknown> {
  return requestJson(`/admin/rules/${encodeURIComponent(ruleId)}/rollback`, {
    method: "POST",
    token,
    body: { target_version, reason },
  });
}

export function fetchManagedMLModels(
  token: string
): Promise<{ items: ManagedMLModelItem[] }> {
  return requestJson("/admin/ml-models", { method: "GET", token });
}

export function transitionMLModelLifecycle(
  token: string,
  modelId: number,
  action: "activate" | "deactivate" | "retire" | "verify"
): Promise<ManagedMLModelItem> {
  return requestJson(`/admin/ml-models/${modelId}/lifecycle`, {
    method: "POST",
    token,
    body: { action },
  });
}

export function fetchSystemSettings(
  token: string
): Promise<{ items: SystemSettingItem[] }> {
  return requestJson("/admin/settings", { method: "GET", token });
}

export function upsertSystemSetting(
  token: string,
  payload: { setting_key: string; setting_value: string; value_type?: string; description?: string }
): Promise<SystemSettingItem> {
  return requestJson("/admin/settings", { method: "PUT", token, body: payload });
}

export function fetchAuditIntelligence(
  token: string,
  params?: { search?: string; role?: string; page?: number }
): Promise<{
  items: AuditIntelligenceItem[];
  pagination: { page: number; per_page: number; total: number; pages: number };
}> {
  const qs = new URLSearchParams();
  if (params?.search) qs.set("search", params.search);
  if (params?.role) qs.set("role", params.role);
  if (params?.page) qs.set("page", String(params.page));
  const query = qs.toString();
  return requestJson(`/admin/audit-intelligence${query ? `?${query}` : ""}`, {
    method: "GET",
    token,
  });
}

export async function exportAuditIntelligenceCsv(token: string): Promise<void> {
  const url = `${getApiBaseUrl().replace(/\/+$/, "")}/admin/audit-intelligence/export`;
  const res = await fetch(url, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new ApiError("Audit CSV export failed.", res.status);
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = "truclaim_audit_logs.csv";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}
