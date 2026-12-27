import { requestJson } from "./api";
import type {
  GraphAnalyzeResponse,
  GraphEntityNeighborhood,
  GraphNetworkDetail,
  GraphNetworkFinding,
  GraphOverview,
  NetworkClusterSummary,
} from "../types/graph";

export function fetchGraphOverview(token: string): Promise<GraphOverview> {
  return requestJson<GraphOverview>("/graph/overview", {
    method: "GET",
    token,
  });
}

export function fetchNetworks(
  token: string,
  params?: { page?: number; per_page?: number; min_risk?: string }
): Promise<{
  items: NetworkClusterSummary[];
  pagination: { page: number; per_page: number; total: number; pages: number };
  limitations_note: string;
}> {
  const search = new URLSearchParams();
  if (params?.page) search.set("page", String(params.page));
  if (params?.per_page) search.set("per_page", String(params.per_page));
  if (params?.min_risk) search.set("min_risk", params.min_risk);
  const qs = search.toString();
  return requestJson(`/graph/networks${qs ? `?${qs}` : ""}`, {
    method: "GET",
    token,
  });
}

export function fetchNetworkDetail(
  token: string,
  clusterId: string
): Promise<GraphNetworkDetail> {
  return requestJson<GraphNetworkDetail>(`/graph/networks/${encodeURIComponent(clusterId)}`, {
    method: "GET",
    token,
  });
}

export function fetchEntityNeighborhood(
  token: string,
  entityType: string,
  entityId: number
): Promise<GraphEntityNeighborhood> {
  return requestJson<GraphEntityNeighborhood>(
    `/graph/entities/${encodeURIComponent(entityType)}/${entityId}`,
    {
      method: "GET",
      token,
    }
  );
}

export function runGraphAnalysis(
  token: string,
  options?: { force?: boolean }
): Promise<GraphAnalyzeResponse> {
  return requestJson<GraphAnalyzeResponse>("/graph/analyze", {
    method: "POST",
    token,
    body: { force: Boolean(options?.force) },
  });
}

export function fetchGraphFindings(
  token: string,
  params?: { page?: number; per_page?: number; risk_category?: string; pattern_type?: string }
): Promise<{
  run: unknown;
  items: GraphNetworkFinding[];
  pagination: { page: number; per_page: number; total: number; pages: number };
  limitations_note: string;
}> {
  const search = new URLSearchParams();
  if (params?.page) search.set("page", String(params.page));
  if (params?.per_page) search.set("per_page", String(params.per_page));
  if (params?.risk_category) search.set("risk_category", params.risk_category);
  if (params?.pattern_type) search.set("pattern_type", params.pattern_type);
  const qs = search.toString();
  return requestJson(`/graph/findings${qs ? `?${qs}` : ""}`, {
    method: "GET",
    token,
  });
}

export function fetchGraphFindingDetail(
  token: string,
  findingId: string
): Promise<GraphNetworkFinding> {
  return requestJson<GraphNetworkFinding>(`/graph/findings/${encodeURIComponent(findingId)}`, {
    method: "GET",
    token,
  });
}
