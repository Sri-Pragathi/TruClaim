import type { CytoscapeGraphElements } from "./graph";

export type CaseRiskCategory = "Low" | "Medium" | "High" | "Critical";

export interface CaseRelatedClaim {
  claim_id: number;
  claim_number: string;
  status: string;
  total_billed_amount: number;
  length_of_stay_days: number;
  primary_diagnosis_code: string;
  relationship_role: string;
  link_reason: string;
}

export interface CaseObjectiveItem {
  id: number;
  title: string;
  description: string | null;
  status: "pending" | "in_progress" | "completed" | "blocked";
  completed_at: string | null;
}

export interface EvidenceCorrelationItem {
  id: number;
  investigation_id: number | null;
  correlation_uid: string;
  correlation_type: string;
  related_claim_ids: number[];
  related_investigation_ids: number[];
  supporting_evidence: Array<Record<string, unknown>>;
  detection_source: string;
  severity: CaseRiskCategory;
  explanation: string;
  verification_status: "unverified" | "verified" | "dismissed";
  verified_at: string | null;
  detected_at: string | null;
}

export interface CaseRiskAssessmentItem {
  id: number;
  investigation_id: number;
  assessment_version: number;
  methodology_version: string;
  overall_score: number;
  risk_category: CaseRiskCategory;
  contributing_claims: Array<{
    claim_id: number;
    claim_number: string;
    score: number;
    risk_category: CaseRiskCategory;
    source: string;
  }>;
  correlations_summary: EvidenceCorrelationItem[];
  repeated_indicators: Array<{
    indicator_type: string;
    severity: CaseRiskCategory;
    correlation_uid: string;
  }>;
  evidence_gaps: string[];
  mitigating_factors: Array<{ source_type: string; record_id: number; summary: string }>;
  explanation: {
    verified_facts: Array<{ statement: string }>;
    ai_generated_hypotheses: Array<{ hypothesis: string; uncertainty: string }>;
    recommendations: Array<{ action: string; addresses: string }>;
  };
  assessed_at: string | null;
}

export interface CaseIntelligenceOverview {
  investigation_id: number;
  status: string;
  priority: string;
  primary_claim_id: number;
  related_claims: CaseRelatedClaim[];
  entities: {
    patients: Array<{ id: number; external_patient_ref: string; age_band: string; region: string }>;
    hospitals: Array<{ id: number; hospital_code: string; name: string; city: string }>;
    providers: Array<{ id: number; provider_code: string; full_name: string; specialty: string }>;
    policies: Array<{ id: number; policy_number: string; plan_type: string }>;
  };
  objectives: CaseObjectiveItem[];
  correlations: EvidenceCorrelationItem[];
  latest_case_risk: CaseRiskAssessmentItem | null;
  case_risk_history: CaseRiskAssessmentItem[];
}

export interface CaseRelationshipGraphResponse {
  investigation_id: number;
  elements: CytoscapeGraphElements;
  node_count: number;
  edge_count: number;
}

export interface CaseAISummaryResponse {
  source: string;
  verified_facts: Array<{ statement: string }>;
  ai_generated_hypotheses: Array<{ hypothesis: string; uncertainty: string }>;
  recommendations: Array<{ action: string; addresses: string }>;
  suggested_questions: string[];
}
