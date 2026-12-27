export interface CopilotCitation {
  source_type:
    | "claim"
    | "document"
    | "extracted_field"
    | "detection_signal"
    | "risk_assessment"
    | "graph_finding"
    | "document_inconsistency"
    | "evidence_record"
    | "investigation_activity";
  source_id: string;
  label: string;
  section_anchor?: string | null;
}

export interface VerifiedFactItem {
  statement: string;
  citations: CopilotCitation[];
}

export interface AIHypothesisItem {
  hypothesis: string;
  rationale: string;
  uncertainty_note: string;
  alternative_explanations: string[];
  citations: CopilotCitation[];
}

export interface CopilotRecommendationItem {
  action: string;
  addresses_gap: string;
  priority: "low" | "medium" | "high";
  citations: CopilotCitation[];
}

export interface CopilotStructuredResponse {
  summary_headline: string;
  verified_facts: VerifiedFactItem[];
  hypotheses: AIHypothesisItem[];
  recommendations: CopilotRecommendationItem[];
  evidence_gaps: string[];
  insufficient_evidence: boolean;
  integrity_notice: string;
}

export interface CopilotMessageItem {
  id: number;
  conversation_id: number;
  role: "user" | "assistant";
  content: string;
  structured_response: CopilotStructuredResponse | null;
  citations_validated: boolean;
  model_name: string | null;
  created_at: string | null;
}

export interface CopilotConversationItem {
  id: number;
  conversation_uid: string;
  claim_id: number;
  investigation_id: number | null;
  user_id: number;
  title: string;
  created_at: string | null;
  updated_at: string | null;
  messages?: CopilotMessageItem[];
}
