export type PredictiveRiskCategory = "Low" | "Medium" | "High" | "Critical";

export interface PredictiveTrendPoint {
  month: string;
  claim_count: number;
  total_billed: number;
  high_risk_count: number;
  avg_anomaly_score: number | null;
}

export interface ProviderHospitalProfile {
  provider_id?: number;
  provider_code?: string;
  full_name?: string;
  specialty?: string;
  hospital_id?: number;
  hospital_code?: string;
  name?: string;
  claim_count: number;
  avg_billed_amount: number;
  avg_los_days: number;
  high_risk_count: number;
  top_diagnoses: string[];
  limitation_note: string;
}

export interface EmergingPatternItem {
  id: number;
  pattern_uid: string;
  pattern_category: string;
  title: string;
  methodology: string;
  observation_period: string;
  frequency: number;
  severity: PredictiveRiskCategory;
  trend: string;
  supporting_claim_ids: number[];
  explanation: string;
  verification_status: "unverified" | "verified" | "dismissed";
}

export interface PrioritizedQueueItem {
  claim_id: number;
  claim_number: string;
  investigation_id: number | null;
  investigation_status: string;
  risk_category: string;
  priority_score: number;
  priority_category: PredictiveRiskCategory;
  contributing_factors: string[];
  explanation: string;
  suggested_next_action: string;
}

export interface ModelGovernanceSummary {
  models: Array<{
    id: number;
    model_name: string;
    version: string;
    algorithm: string;
    lifecycle_status: string;
    is_active: boolean;
    trained_at: string | null;
    feature_schema_version: string;
    integrity: { integrity_status: string; sha256_match: boolean };
  }>;
  drift_indicators: {
    status: string;
    sample_size: number;
    mean_shift: number | null;
    warning: string | null;
  };
  governance_notice: string;
}

export interface PredictiveDashboardResponse {
  range: string;
  integrity_notice: string;
  coverage: {
    total_claims: number;
    assessed_claims: number;
    coverage_percentage: number;
  };
  trends: PredictiveTrendPoint[];
  provider_profiles: ProviderHospitalProfile[];
  hospital_profiles: ProviderHospitalProfile[];
  emerging_patterns: EmergingPatternItem[];
  prioritized_queue: PrioritizedQueueItem[];
  model_governance: ModelGovernanceSummary | null;
}

export interface PredictiveNarrativeResponse {
  source: string;
  verified_facts: Array<{ statement: string }>;
  ai_generated_hypotheses: Array<{ hypothesis: string; uncertainty: string }>;
  recommendations: Array<{ action: string; addresses: string }>;
}
