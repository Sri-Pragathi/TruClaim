import { requestJson } from "./api";
import type {
  EmergingPatternItem,
  PredictiveDashboardResponse,
  PredictiveNarrativeResponse
} from "../types/predictiveIntelligence";

export async function fetchPredictiveDashboard(
  token: string,
  params: { range?: string; riskCategory?: string; patternType?: string } = {}
): Promise<PredictiveDashboardResponse> {
  const qs = new URLSearchParams();
  if (params.range) qs.set("range", params.range);
  if (params.riskCategory) qs.set("risk_category", params.riskCategory);
  if (params.patternType) qs.set("pattern_type", params.patternType);
  const query = qs.toString();
  return requestJson<PredictiveDashboardResponse>(
    `/api/v1/predictive/dashboard${query ? `?${query}` : ""}`,
    { token }
  );
}

export async function discoverEmergingPatterns(
  token: string,
  observationPeriod = "all"
): Promise<{ newly_discovered_count: number; items: EmergingPatternItem[] }> {
  return requestJson("/api/v1/predictive/patterns/discover", {
    method: "POST",
    body: { observation_period: observationPeriod },
    token
  });
}

export async function verifyEmergingPattern(
  token: string,
  patternId: number,
  verificationStatus: "verified" | "dismissed"
): Promise<EmergingPatternItem> {
  return requestJson<EmergingPatternItem>(
    `/api/v1/predictive/patterns/${patternId}/verify`,
    { method: "POST", body: { verification_status: verificationStatus }, token }
  );
}

export async function fetchPredictiveNarrative(
  token: string,
  question?: string,
  range = "all"
): Promise<PredictiveNarrativeResponse> {
  return requestJson<PredictiveNarrativeResponse>(
    "/api/v1/predictive/narrative",
    { method: "POST", body: { question, range }, token }
  );
}
