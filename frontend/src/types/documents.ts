export type DocumentType =
  | "discharge_summary"
  | "itemized_bill"
  | "admission_record"
  | "diagnostic_report"
  | "prescription"
  | "insurance_policy"
  | "other";

export interface DocumentPageItem {
  id: number;
  page_number: number;
  ocr_engine: string;
  normalized_text: string | null;
  tables: string[][][];
  ocr_confidence: number | null;
}

export interface ExtractedFieldItem {
  id: number;
  document_id: number;
  extraction_id: number;
  field_category: string;
  field_name: string;
  extracted_value: string | null;
  original_value: string | null;
  source_page: number | null;
  ocr_confidence: number | null;
  extraction_confidence: number | null;
  verification_status: "pending" | "verified" | "corrected" | "rejected";
  verified_by_id: number | null;
  verified_at: string | null;
  correction_reason: string | null;
}

export interface ClaimDocumentItem {
  id: number;
  claim_id: number;
  document_type: DocumentType | string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  page_count: number | null;
  processing_status: string;
  reviewed_by_id: number | null;
  reviewed_at: string | null;
  created_at: string | null;
  latest_extraction: {
    id: number;
    ocr_engine: string;
    ocr_confidence: number | null;
    verification_status: string;
    structured_data: Record<string, unknown>;
    discrepancies: Record<string, unknown>;
    created_at: string | null;
  } | null;
  pages?: DocumentPageItem[];
  fields?: ExtractedFieldItem[];
}

export interface DocumentInconsistencyItem {
  id: number;
  finding_uid: string;
  claim_id: number;
  finding_category: string;
  severity: "Low" | "Medium" | "High" | "Critical";
  documents_involved: Array<{
    document_id: number;
    filename: string;
    document_type: string;
  }>;
  page_references: Array<{ document_id: number; page: number }>;
  conflicting_values: Array<Record<string, unknown>>;
  explanation: string;
  supporting_evidence: Array<Record<string, unknown>>;
  resolution_status: "open" | "resolved" | "dismissed";
  resolved_by_id: number | null;
  resolved_at: string | null;
  resolution_note: string | null;
  created_at: string | null;
}
