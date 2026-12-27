import { requestJson } from "./api";
import type {
  AnalyticsRangeKey,
  ExecutiveAnalyticsResponse,
  InvestigatorPersonalAnalyticsResponse,
  ProviderIntelligenceResponse,
} from "../types/analytics";

export function fetchExecutiveAnalytics(
  token: string,
  params?: {
    range?: AnalyticsRangeKey;
    start_date?: string;
    end_date?: string;
    risk_category?: string;
  }
): Promise<ExecutiveAnalyticsResponse> {
  const qs = new URLSearchParams();
  if (params?.range) qs.set("range", params.range);
  if (params?.start_date) qs.set("start_date", params.start_date);
  if (params?.end_date) qs.set("end_date", params.end_date);
  if (params?.risk_category) qs.set("risk_category", params.risk_category);
  const query = qs.toString();
  return requestJson(`/analytics/executive${query ? `?${query}` : ""}`, {
    method: "GET",
    token,
  });
}

export function fetchProviderIntelligence(
  token: string,
  params?: { range?: AnalyticsRangeKey; page?: number; per_page?: number }
): Promise<ProviderIntelligenceResponse> {
  const qs = new URLSearchParams();
  if (params?.range) qs.set("range", params.range);
  if (params?.page) qs.set("page", String(params.page));
  if (params?.per_page) qs.set("per_page", String(params.per_page));
  const query = qs.toString();
  return requestJson(`/analytics/providers${query ? `?${query}` : ""}`, {
    method: "GET",
    token,
  });
}

export function fetchInvestigatorPersonalAnalytics(
  token: string,
  range: AnalyticsRangeKey = "30d"
): Promise<InvestigatorPersonalAnalyticsResponse> {
  return requestJson(`/analytics/investigator?range=${encodeURIComponent(range)}`, {
    method: "GET",
    token,
  });
}
