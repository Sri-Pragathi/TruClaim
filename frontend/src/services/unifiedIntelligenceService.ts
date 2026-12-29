import { requestJson } from "./api";
import type {
  AssessmentComparison,
  IntelligenceAdminOverview,
  IntelligenceConfigItem,
  UnifiedIntelligenceAssessment
} from "../types/unifiedIntelligence";

export async function runUnifiedAssessment(
  token: string,
  claimId: number,
  useAi = false
): Promise<UnifiedIntelligenceAssessment> {
  return requestJson<UnifiedIntelligenceAssessment>(
    `/api/v1/claims/${claimId}/intelligence/assess`,
    { method: "POST", body: { use_ai: useAi }, token }
  );
}

export async function fetchLatestUnifiedAssessment(
  token: string,
  claimId: number
): Promise<{ assessment: UnifiedIntelligenceAssessment | null }> {
  return requestJson<{ assessment: UnifiedIntelligenceAssessment | null }>(
    `/api/v1/claims/${claimId}/intelligence/latest`,
    { token }
  );
}

export async function fetchUnifiedAssessmentHistory(
  token: string,
  claimId: number
): Promise<{ items: UnifiedIntelligenceAssessment[] }> {
  return requestJson<{ items: UnifiedIntelligenceAssessment[] }>(
    `/api/v1/claims/${claimId}/intelligence/history`,
    { token }
  );
}

export async function compareUnifiedAssessments(
  token: string,
  claimId: number,
  v1: number,
  v2: number
): Promise<AssessmentComparison> {
  return requestJson<AssessmentComparison>(
    `/api/v1/claims/${claimId}/intelligence/compare?v1=${v1}&v2=${v2}`,
    { token }
  );
}

export async function fetchIntelligenceAdminOverview(
  token: string
): Promise<IntelligenceAdminOverview> {
  return requestJson<IntelligenceAdminOverview>(
    "/api/v1/admin/intelligence/config",
    { token }
  );
}

export async function updateIntelligenceConfig(
  token: string,
  payload: {
    weights: Record<string, number>;
    thresholds: Record<string, number>;
    methodology_notes?: string;
    reason?: string;
  }
): Promise<IntelligenceConfigItem> {
  return requestJson<IntelligenceConfigItem>(
    "/api/v1/admin/intelligence/config",
    { method: "PUT", body: payload, token }
  );
}

export async function rollbackIntelligenceConfig(
  token: string,
  targetVersion: number,
  reason?: string
): Promise<IntelligenceConfigItem> {
  return requestJson<IntelligenceConfigItem>(
    "/api/v1/admin/intelligence/config/rollback",
    { method: "POST", body: { target_version: targetVersion, reason }, token }
  );
}
