export type IntelligenceRiskCategory = "Low" | "Medium" | "High" | "Critical";

export interface EngineContributionItem {
  engine: string;
  label: string;
  status: "available" | "missing" | "failed";
  raw_score: number | null;
  weight: number;
  weighted_contribution: number | null;
  version: string;
  signal_count: number;
}

export interface EvidenceRefItem {
  source_type: string;
  record_id?: number;
  signal_code?: string;
  finding_uid?: string;
  field?: string;
  [key: string]: unknown;
}

export interface RankedRiskFactor {
  rank: number;
  factor_id: string;
  factor_name: string;
  severity: IntelligenceRiskCategory;
  contributing_engine: string;
  corroborated_by: string[];
  evidence_refs: EvidenceRefItem[];
  contribution: number;
  explanation: string;
  verification_action: string;
}

export interface MitigatingFactorItem {
  source_type: string;
  record_id: number;
  summary: string;
}

export interface UnifiedExplanation {
  explanation_source: string;
  verified_facts: Array<{ statement: string; citations: EvidenceRefItem[] }>;
  ai_generated_hypotheses: Array<{ hypothesis: string; uncertainty: string }>;
  recommendations: Array<{ action: string; addresses: string }>;
  limitations: string[];
  integrity_notice: string;
}

export interface UnifiedIntelligenceAssessment {
  id: number;
  claim_id: number;
  assessment_version: number;
  config_version: number;
  overall_score: number;
  risk_category: IntelligenceRiskCategory;
  confidence_score: number | null;
  methodology_version: string;
  engine_contributions: EngineContributionItem[];
  ranked_factors: RankedRiskFactor[];
  evidence_refs: EvidenceRefItem[];
  missing_evidence: string[];
  mitigating_factors: MitigatingFactorItem[];
  explanation: UnifiedExplanation;
  engine_failures: Array<{ engine: string; error: string }>;
  assessed_by_id: number | null;
  assessed_at: string | null;
}

export interface AssessmentComparison {
  claim_id: number;
  from_version: number;
  to_version: number;
  score_delta: number;
  from_category: IntelligenceRiskCategory;
  to_category: IntelligenceRiskCategory;
  newly_detected_factors: RankedRiskFactor[];
  resolved_factors: RankedRiskFactor[];
  from_config_version: number;
  to_config_version: number;
}

export interface IntelligenceConfigItem {
  id: number;
  version: number;
  is_active: boolean;
  weights: Record<string, number>;
  thresholds: Record<string, number>;
  methodology_notes: string;
  change_reason: string | null;
  created_by_id: number | null;
  created_at: string | null;
}

export interface IntelligenceAdminOverview {
  methodology_version: string;
  active_config: IntelligenceConfigItem;
  config_history: IntelligenceConfigItem[];
  statistics: {
    total_assessments: number;
    partial_or_failed_engine_assessments: number;
    risk_category_distribution: Record<string, number>;
  };
  engine_availability: Record<string, number>;
}
