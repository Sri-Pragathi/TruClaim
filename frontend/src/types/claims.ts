export type ClaimStatus =
  | "submitted"
  | "under_review"
  | "flagged"
  | "escalated"
  | "approved"
  | "rejected"
  | "closed";

export type RiskCategory = "Low" | "Medium" | "High" | "Critical";

export interface ClaimSummary {
  id: number;
  claim_number: string;
  patient_ref: string | null;
  hospital: {
    id: number;
    name: string;
    hospital_code: string;
  } | null;
  admission_date: string | null;
  discharge_date: string | null;
  length_of_stay_days: number;
  primary_diagnosis_code: string;
  total_billed_amount: string;
  status: ClaimStatus;
  risk_category: RiskCategory | null;
  overall_score: string | null;
  assigned_investigator: {
    id: number;
    full_name: string;
  } | null;
  updated_at: string | null;
}

export interface ClaimsPagination {
  page: number;
  per_page: number;
  total: number;
  total_pages: number;
}

export interface ClaimsListResponse {
  status: string;
  claims: ClaimSummary[];
  pagination: ClaimsPagination;
}

export interface ClaimDetails {
  id: number;
  claim_number: string;
  status: ClaimStatus;
  allowed_transitions: ClaimStatus[];
  is_synthetic: boolean;
  created_at: string | null;
  updated_at: string | null;
  patient: {
    id: number;
    external_patient_ref: string;
    age_band: string;
    gender: string;
    region: string;
  } | null;
  hospital: {
    id: number;
    hospital_code: string;
    name: string;
    facility_type: string;
    city: string;
    region: string;
  } | null;
  providers: Array<{
    id: number;
    provider_code: string;
    full_name: string;
    specialty: string;
    provider_role: string;
  }>;
  hospitalization: {
    admission_date: string;
    discharge_date: string;
    length_of_stay_days: number;
    admission_type: string;
    primary_diagnosis_code: string;
    secondary_diagnosis_codes: string[];
    procedure_codes: string[];
  };
  financials: {
    total_billed_amount: string;
    approved_amount: string | null;
    policy: {
      id: number;
      policy_number: string;
      insurer_name: string;
      plan_type: string;
      coverage_limit: string;
    } | null;
  };
  items: Array<{
    id: number;
    item_code: string;
    category: string;
    description: string;
    quantity: number;
    unit_price: string;
    total_price: string;
  }>;
  status_history: Array<{
    id: number;
    previous_status: string | null;
    new_status: string;
    reason: string | null;
    changed_at: string | null;
    changed_by: {
      id: number;
      full_name: string;
      role: string;
    } | null;
  }>;
  investigation_assignment: {
    investigation_id: number;
    status: string;
    priority: string;
    escalated_to_admin: boolean;
    opened_at: string | null;
    assigned_investigator: {
      id: number;
      full_name: string;
      email: string;
    } | null;
  } | null;
  documents: Array<{
    id: number;
    document_type: string;
    original_filename: string;
    mime_type: string;
    file_size_bytes: number;
    processing_status: string;
    created_at: string | null;
  }>;
  risk_assessment: {
    id: number;
    overall_score: string;
    risk_category: RiskCategory;
    model_confidence: string | null;
    explanation_summary: string;
    assessed_at: string;
  } | null;
  detection_signals: Array<{
    id: number;
    engine_type: string;
    signal_code: string;
    signal_name: string;
    score: string;
    severity: RiskCategory;
    explanation: string;
    category?: string;
    description?: string;
    observed_value?: string;
    expected_value?: string | null;
    evidence_references?: string[];
    rule_version?: string;
    created_at?: string | null;
  }>;
  anomaly_assessment?: AnomalyAssessment | null;
}

export interface AnomalyFeatureContribution {
  feature: string;
  description: string;
  observed_value: number;
  contribution: number;
}

export interface AnomalyAssessment {
  signal_id: number;
  engine_type: string;
  anomaly_score: number;
  raw_decision_score: number | null;
  anomaly_classification: string;
  severity: RiskCategory;
  model_name: string | null;
  model_version: string | null;
  feature_schema_version: string | null;
  explanation_method: string | null;
  explanation_summary: string;
  limitations_note: string | null;
  top_contributing_features: AnomalyFeatureContribution[];
  evaluated_at: string | null;
}

export interface ClaimAnomalyResponse {
  status: string;
  anomaly_assessment: AnomalyAssessment | null;
}

export interface ClaimEvaluationResponse {
  status: string;
  reused_existing: boolean;
  history_count: number;
  risk_assessment: ClaimDetails["risk_assessment"];
  detection_signals: ClaimDetails["detection_signals"];
}

export interface ClaimDetailsResponse {
  status: string;
  claim: ClaimDetails;
}

export interface ClaimsMetadataResponse {
  status: string;
  hospitals: Array<{ id: number; hospital_code: string; name: string }>;
  providers: Array<{ id: number; provider_code: string; full_name: string }>;
  patients: Array<{
    id: number;
    external_patient_ref: string;
    age_band: string;
    gender: string;
    region: string;
  }>;
  policies: Array<{
    id: number;
    policy_number: string;
    patient_id: number;
    insurer_name: string;
  }>;
  investigators: Array<{ id: number; full_name: string; email: string }>;
  statuses: ClaimStatus[];
}

export interface ClaimsListQuery {
  search?: string;
  status?: string;
  risk_category?: string;
  hospital_id?: string;
  provider_id?: string;
  date_from?: string;
  date_to?: string;
  sort_by?: string;
  sort_dir?: "asc" | "desc";
  page?: number;
  per_page?: number;
}
