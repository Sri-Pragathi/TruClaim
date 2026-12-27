export type AnalyticsRangeKey = "7d" | "30d" | "90d" | "12m" | "custom" | "all";

export interface ExecutiveAnalyticsResponse {
  window: {
    range: AnalyticsRangeKey;
    start: string | null;
    end: string;
  };
  kpis: {
    total_claims_processed: number;
    previous_period_claims: number;
    claims_delta_pct: number | null;
    total_billed_amount: number;
    claims_under_investigation: number;
    high_critical_risk_claims: number;
    investigation_completion_rate: number;
    overdue_investigations: number;
    pending_document_fields: number;
  };
  risk_intelligence: {
    category_breakdown: Record<"Low" | "Medium" | "High" | "Critical", number>;
    signals_by_engine: Record<"rule" | "ml" | "anomaly" | "graph", number>;
    claim_trends: Array<{
      period: string;
      claim_count: number;
      billed_amount: number;
    }>;
  };
  investigation_intelligence: {
    total_investigations: number;
    status_distribution: Record<string, number>;
    completion_rate: number;
    overdue_count: number;
    evidence_status_distribution: Record<string, number>;
    finding_status_distribution: Record<string, number>;
  };
  document_intelligence: {
    processing_status_distribution: Record<string, number>;
    document_type_distribution: Record<string, number>;
    pending_field_verifications: number;
    inconsistencies_by_category: Record<string, number>;
  };
  network_intelligence: {
    has_run: boolean;
    run_key: string | null;
    node_count: number;
    edge_count: number;
    component_count: number;
    finding_count: number;
    severity_breakdown: Record<string, number>;
  };
  hospital_patterns: Array<{
    hospital_id: number;
    hospital_name: string;
    claim_count: number;
    total_billed: number;
    avg_billed: number;
  }>;
  integrity_disclaimer: string;
}

export interface ProviderIntelligenceItem {
  provider_id: number;
  provider_code: string;
  full_name: string;
  specialty: string;
  risk_tier: string;
  claim_count: number;
  distinct_patients: number;
  total_billed: number;
  avg_billed: number;
  high_value_claims: number;
}

export interface ProviderIntelligenceResponse {
  items: ProviderIntelligenceItem[];
  pagination: { page: number; per_page: number; total: number; pages: number };
  integrity_disclaimer: string;
}

export interface InvestigatorPersonalAnalyticsResponse {
  scope: "assigned";
  window: { range: AnalyticsRangeKey; start: string | null; end: string };
  assigned_claims_count: number;
  active_investigations_count: number;
  completed_investigations_count: number;
  overdue_count: number;
  risk_distribution: Record<"Low" | "Medium" | "High" | "Critical", number>;
  pending_evidence_reviews: number;
  pending_document_field_reviews: number;
  activity_events_count: number;
  integrity_disclaimer: string;
}
