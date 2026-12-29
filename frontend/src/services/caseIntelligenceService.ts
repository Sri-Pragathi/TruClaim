import { getApiBaseUrl, requestJson } from "./api";
import type {
  CaseAISummaryResponse,
  CaseIntelligenceOverview,
  CaseObjectiveItem,
  CaseRelationshipGraphResponse,
  CaseRiskAssessmentItem,
  EvidenceCorrelationItem
} from "../types/caseIntelligence";

export async function fetchCaseIntelligenceOverview(
  token: string,
  invId: number
): Promise<CaseIntelligenceOverview> {
  return requestJson<CaseIntelligenceOverview>(
    `/api/v1/investigations/${invId}/case-intelligence`,
    { token }
  );
}

export async function linkClaimToCase(
  token: string,
  invId: number,
  claimId: number,
  relationshipRole = "related",
  linkReason = ""
): Promise<unknown> {
  return requestJson(`/api/v1/investigations/${invId}/case-claims`, {
    method: "POST",
    body: { claim_id: claimId, relationship_role: relationshipRole, link_reason: linkReason },
    token
  });
}

export async function createCaseObjective(
  token: string,
  invId: number,
  title: string
): Promise<CaseObjectiveItem> {
  return requestJson<CaseObjectiveItem>(
    `/api/v1/investigations/${invId}/objectives`,
    { method: "POST", body: { title }, token }
  );
}

export async function updateCaseObjectiveStatus(
  token: string,
  invId: number,
  objId: number,
  status: CaseObjectiveItem["status"]
): Promise<CaseObjectiveItem> {
  return requestJson<CaseObjectiveItem>(
    `/api/v1/investigations/${invId}/objectives/${objId}`,
    { method: "PATCH", body: { status }, token }
  );
}

export async function runCrossClaimCorrelation(
  token: string,
  invId: number
): Promise<{ investigation_id: number; newly_detected_count: number; items: EvidenceCorrelationItem[] }> {
  return requestJson(
    `/api/v1/investigations/${invId}/correlations/run`,
    { method: "POST", token }
  );
}

export async function verifyEvidenceCorrelation(
  token: string,
  invId: number,
  corrId: number,
  verificationStatus: "verified" | "dismissed"
): Promise<EvidenceCorrelationItem> {
  return requestJson<EvidenceCorrelationItem>(
    `/api/v1/investigations/${invId}/correlations/${corrId}/verify`,
    { method: "POST", body: { verification_status: verificationStatus }, token }
  );
}

export async function fetchCaseRelationshipGraph(
  token: string,
  invId: number,
  filters?: { relationshipType?: string; severity?: string }
): Promise<CaseRelationshipGraphResponse> {
  const params = new URLSearchParams();
  if (filters?.relationshipType) params.set("relationship_type", filters.relationshipType);
  if (filters?.severity) params.set("severity", filters.severity);
  const qs = params.toString();
  return requestJson<CaseRelationshipGraphResponse>(
    `/api/v1/investigations/${invId}/relationship-graph${qs ? `?${qs}` : ""}`,
    { token }
  );
}

export async function runCaseRiskAssessment(
  token: string,
  invId: number
): Promise<CaseRiskAssessmentItem> {
  return requestJson<CaseRiskAssessmentItem>(
    `/api/v1/investigations/${invId}/case-risk/assess`,
    { method: "POST", token }
  );
}

export async function fetchCaseAISummary(
  token: string,
  invId: number,
  question?: string
): Promise<CaseAISummaryResponse> {
  return requestJson<CaseAISummaryResponse>(
    `/api/v1/investigations/${invId}/ai-summary`,
    { method: "POST", body: { question }, token }
  );
}

export async function downloadCaseReport(
  token: string,
  invId: number,
  format: "pdf" | "csv" | "xlsx"
): Promise<Blob> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/investigations/${invId}/case-report/export?format=${format}`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  if (!response.ok) {
    throw new Error(`Failed to export ${format.toUpperCase()} case report.`);
  }
  return response.blob();
}
