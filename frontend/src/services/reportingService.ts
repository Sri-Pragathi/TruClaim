import { ApiError, getApiBaseUrl, requestJson } from "./api";
import type {
  GeneratedReportItem,
  ReportCategoryItem,
  ReportFormat,
  ReportPreviewData,
  ReportTemplateItem,
} from "../types/reporting";

export function fetchReportCategories(
  token: string
): Promise<{ categories: ReportCategoryItem[]; formats: ReportFormat[] }> {
  return requestJson("/reports/categories", { method: "GET", token });
}

export function previewReport(
  token: string,
  payload: { category: string; filters?: Record<string, unknown>; sections?: string[] }
): Promise<ReportPreviewData> {
  return requestJson("/reports/preview", { method: "POST", token, body: payload });
}

export function generateReport(
  token: string,
  payload: {
    category: string;
    output_format: ReportFormat;
    filters?: Record<string, unknown>;
    sections?: string[];
  }
): Promise<GeneratedReportItem> {
  return requestJson("/reports/generate", { method: "POST", token, body: payload });
}

export function fetchReportHistory(
  token: string
): Promise<{ items: GeneratedReportItem[] }> {
  return requestJson("/reports/history", { method: "GET", token });
}

export async function downloadReportFile(
  token: string,
  reportId: number,
  filename: string
): Promise<void> {
  const url = `${getApiBaseUrl().replace(/\/+$/, "")}/reports/history/${reportId}/download`;
  const res = await fetch(url, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    throw new ApiError("Unable to download report file.", res.status);
  }
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}

export function fetchReportTemplates(
  token: string
): Promise<{ items: ReportTemplateItem[] }> {
  return requestJson("/reports/templates", { method: "GET", token });
}

export function createReportTemplate(
  token: string,
  payload: {
    name: string;
    category: string;
    output_format: ReportFormat;
    filters?: Record<string, unknown>;
  }
): Promise<ReportTemplateItem> {
  return requestJson("/reports/templates", { method: "POST", token, body: payload });
}

export function duplicateReportTemplate(
  token: string,
  templateId: number
): Promise<ReportTemplateItem> {
  return requestJson(`/reports/templates/${templateId}/duplicate`, {
    method: "POST",
    token,
  });
}

export function runReportTemplate(
  token: string,
  templateId: number
): Promise<GeneratedReportItem> {
  return requestJson(`/reports/templates/${templateId}/run`, {
    method: "POST",
    token,
  });
}

export function deleteReportTemplate(
  token: string,
  templateId: number
): Promise<{ deleted: boolean; id: number }> {
  return requestJson(`/reports/templates/${templateId}`, {
    method: "DELETE",
    token,
  });
}
