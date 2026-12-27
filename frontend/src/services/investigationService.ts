import { getApiBaseUrl, requestJson } from "./api";
import type {
  EvidenceRecordItem,
  InvestigationDetailResponse,
  InvestigationFindingItem,
  InvestigationNoteItem,
  InvestigationReportData,
  InvestigationSummary,
} from "../types/investigation";

export function fetchInvestigations(
  token: string,
  params?: { status?: string; priority?: string; overdue_only?: boolean; search?: string; page?: number }
): Promise<{
  items: InvestigationSummary[];
  pagination: { page: number; per_page: number; total: number; pages: number };
}> {
  const qs = new URLSearchParams();
  if (params?.status) qs.set("status", params.status);
  if (params?.priority) qs.set("priority", params.priority);
  if (params?.overdue_only) qs.set("overdue_only", "true");
  if (params?.search) qs.set("search", params.search);
  if (params?.page) qs.set("page", String(params.page));
  const query = qs.toString();
  return requestJson(`/investigations${query ? `?${query}` : ""}`, {
    method: "GET",
    token,
  });
}

export function fetchInvestigationDetail(
  token: string,
  invId: number
): Promise<InvestigationDetailResponse> {
  return requestJson(`/investigations/${invId}`, { method: "GET", token });
}

export function updateInvestigationStatus(
  token: string,
  invId: number,
  status: string,
  reason?: string,
  completionSummary?: string
): Promise<InvestigationSummary> {
  return requestJson(`/investigations/${invId}/status`, {
    method: "POST",
    token,
    body: { status, reason, completion_summary: completionSummary },
  });
}

export function registerInvestigationEvidence(
  token: string,
  invId: number,
  payload: {
    evidence_type: string;
    title: string;
    summary: string;
    source_reference?: string;
  }
): Promise<EvidenceRecordItem> {
  return requestJson(`/investigations/${invId}/evidence`, {
    method: "POST",
    token,
    body: payload,
  });
}

export function reviewInvestigationEvidence(
  token: string,
  invId: number,
  evId: number,
  evidence_status: "under_review" | "verified" | "rejected",
  review_note?: string
): Promise<EvidenceRecordItem> {
  return requestJson(`/investigations/${invId}/evidence/${evId}/review`, {
    method: "POST",
    token,
    body: { evidence_status, review_note },
  });
}

export function createInvestigationFinding(
  token: string,
  invId: number,
  payload: {
    title: string;
    finding_category: string;
    severity: string;
    disposition: string;
    rationale: string;
    supporting_evidence_ids: number[];
    submit_for_review?: boolean;
  }
): Promise<InvestigationFindingItem> {
  return requestJson(`/investigations/${invId}/findings`, {
    method: "POST",
    token,
    body: payload,
  });
}

export function reviewInvestigationFinding(
  token: string,
  invId: number,
  findingId: number,
  finding_status: "confirmed" | "dismissed",
  review_reason: string
): Promise<InvestigationFindingItem> {
  return requestJson(`/investigations/${invId}/findings/${findingId}/review`, {
    method: "POST",
    token,
    body: { finding_status, review_reason },
  });
}

export function addInvestigationNote(
  token: string,
  invId: number,
  content: string,
  note_type = "general",
  is_internal = true
): Promise<InvestigationNoteItem> {
  return requestJson(`/investigations/${invId}/notes`, {
    method: "POST",
    token,
    body: { content, note_type, is_internal },
  });
}

export function fetchInvestigationReport(
  token: string,
  invId: number
): Promise<InvestigationReportData> {
  return requestJson(`/investigations/${invId}/report`, { method: "GET", token });
}

export function getInvestigationReportPdfUrl(invId: number): string {
  return `${getApiBaseUrl().replace(/\/+$/, "")}/investigations/${invId}/report/pdf`;
}
