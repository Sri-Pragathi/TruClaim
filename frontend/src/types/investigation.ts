export interface InvestigationSummary {
  id: number;
  claim_id: number;
  claim_number: string | null;
  claim_status: string | null;
  total_billed_amount: number | null;
  assigned_investigator_id: number | null;
  assigned_investigator: { id: number; full_name: string; email: string } | null;
  status: string;
  priority: string;
  escalated_to_admin: boolean;
  due_date: string | null;
  is_overdue: boolean;
  completion_summary: string | null;
  opened_at: string | null;
  closed_at: string | null;
  updated_at: string | null;
}

export interface EvidenceRecordItem {
  id: number;
  investigation_id: number;
  document_id: number | null;
  recorded_by_id: number | null;
  evidence_type: string;
  title: string;
  summary: string;
  source_reference: string | null;
  evidence_status: "collected" | "under_review" | "verified" | "rejected";
  sha256_hash: string | null;
  mime_type: string | null;
  file_size_bytes: number | null;
  has_file: boolean;
  version: number;
  parent_evidence_id: number | null;
  reviewed_by_id: number | null;
  reviewed_at: string | null;
  review_note: string | null;
  is_verified: boolean;
  created_at: string | null;
}

export interface InvestigationFindingItem {
  id: number;
  investigation_id: number;
  author_id: number | null;
  title: string;
  finding_category: string;
  severity: "Low" | "Medium" | "High" | "Critical";
  disposition: string;
  finding_status: "draft" | "under_review" | "confirmed" | "dismissed";
  rationale: string;
  supporting_evidence_ids: number[];
  related_signal_ids: number[];
  review_reason: string | null;
  approved_by_id: number | null;
  approved_at: string | null;
  created_at: string | null;
}

export interface InvestigationNoteItem {
  id: number;
  investigation_id: number;
  author_id: number | null;
  author_name: string;
  note_type: string;
  content: string;
  is_internal: boolean;
  revision_number: number;
  parent_note_id: number | null;
  created_at: string | null;
}

export interface InvestigationActivityItem {
  id: number;
  actor_id: number | null;
  activity_type: string;
  description: string;
  is_system_generated: boolean;
  metadata: Record<string, unknown>;
  created_at: string | null;
}

export interface InvestigationDetailResponse {
  investigation: InvestigationSummary;
  assignments: Array<{
    id: number;
    investigator_id: number;
    assigned_by_id: number | null;
    is_active: boolean;
    reason: string | null;
    assigned_at: string | null;
    unassigned_at: string | null;
  }>;
  evidence: EvidenceRecordItem[];
  findings: InvestigationFindingItem[];
  notes: InvestigationNoteItem[];
  activities: InvestigationActivityItem[];
}

export interface InvestigationReportData {
  generated_at: string;
  investigation: InvestigationSummary;
  claim: {
    id: number;
    claim_number: string;
    status: string;
    total_billed_amount: number;
    length_of_stay_days: number;
    primary_diagnosis_code: string;
    patient_ref: string | null;
    hospital_name: string | null;
  };
  verified_evidence: EvidenceRecordItem[];
  findings: InvestigationFindingItem[];
  rule_detection_results: Array<Record<string, unknown>>;
  ml_anomaly_results: Array<Record<string, unknown>>;
  graph_analysis_findings: Array<Record<string, unknown>>;
  ai_generated_hypotheses_and_recommendations: Array<{
    entry_type: string;
    content: string;
    requires_verification: boolean;
  }>;
  report_integrity_notice: string;
}
