export type ServiceHealthState = "Healthy" | "Degraded" | "Unavailable" | "Not Configured";

export interface ServiceHealthItem {
  name: string;
  status: ServiceHealthState;
  verified: boolean;
  detail: string;
}

export interface SystemHealthResponse {
  checked_at: string;
  services: ServiceHealthItem[];
  warnings: string[];
}

export interface ManagedRuleItem {
  rule_id: string;
  name: string;
  description: string;
  category: string;
  severity: string;
  version: string;
  enabled: boolean;
  thresholds: Record<string, unknown>;
  config_version: number;
  history_count: number;
}

export interface RuleHistoryItem {
  id: number;
  rule_id: string;
  config_version: number;
  enabled: boolean;
  thresholds: Record<string, unknown>;
  change_reason: string | null;
  changed_by_id: number | null;
  created_at: string | null;
}

export interface ManagedMLModelItem {
  id: number;
  model_name: string;
  version: string;
  algorithm: string;
  is_active: boolean;
  lifecycle_status: "active" | "inactive" | "retired";
  metrics: Record<string, unknown>;
  trained_at: string | null;
  integrity_status: "verified" | "missing" | "corrupted" | "untracked";
  artifact_exists: boolean;
  sha256_match: boolean;
}

export interface SystemSettingItem {
  id: number;
  setting_key: string;
  setting_value: string;
  value_type: string;
  description: string | null;
  updated_at: string | null;
}

export interface AuditIntelligenceItem {
  id: number;
  actor_id: number | null;
  actor_role: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string | null;
}
