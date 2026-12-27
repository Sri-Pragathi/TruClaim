export type ReportFormat = "pdf" | "csv" | "xlsx";

export interface ReportCategoryItem {
  id: string;
  title: string;
  admin_only: boolean;
}

export interface ReportPreviewData {
  title: string;
  category: string;
  generated_at: string;
  generated_by: string;
  filters: Record<string, unknown>;
  summary_metrics: Record<string, unknown>;
  narrative_sections: Array<[string, string[]]>;
  columns: string[];
  rows: Array<Array<string | number | boolean | null>>;
  integrity_notice: string;
}

export interface GeneratedReportItem {
  id: number;
  report_uid: string;
  category: string;
  title: string;
  output_format: ReportFormat;
  status: "completed" | "failed";
  filters: Record<string, unknown>;
  row_count: number;
  file_size_bytes: number | null;
  sha256_hash: string | null;
  error_message: string | null;
  generated_by_id: number;
  generated_by_name: string;
  expires_at: string | null;
  created_at: string | null;
}

export interface ReportTemplateItem {
  id: number;
  template_uid: string;
  name: string;
  category: string;
  description: string | null;
  filters: Record<string, unknown>;
  sections: string[];
  output_format: ReportFormat;
  created_by_id: number;
  is_shared: boolean;
  created_at: string | null;
}
