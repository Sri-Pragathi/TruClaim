import { requestJson } from "./api";
import type {
  ClaimAnomalyResponse,
  ClaimDetailsResponse,
  ClaimEvaluationResponse,
  ClaimsListQuery,
  ClaimsListResponse,
  ClaimsMetadataResponse
} from "../types/claims";

export function fetchClaims(
  token: string,
  query: ClaimsListQuery = {}
): Promise<ClaimsListResponse> {
  const params = new URLSearchParams();
  Object.entries(query).forEach(([key, value]) => {
    if (value !== undefined && value !== null && String(value).trim() !== "") {
      params.set(key, String(value));
    }
  });
  const qs = params.toString();
  return requestJson<ClaimsListResponse>(`/claims${qs ? `?${qs}` : ""}`, {
    method: "GET",
    token
  });
}

export function fetchClaimsMetadata(
  token: string
): Promise<ClaimsMetadataResponse> {
  return requestJson<ClaimsMetadataResponse>("/claims/metadata", {
    method: "GET",
    token
  });
}

export function fetchClaimDetails(
  token: string,
  claimId: number
): Promise<ClaimDetailsResponse> {
  return requestJson<ClaimDetailsResponse>(`/claims/${claimId}`, {
    method: "GET",
    token
  });
}

export function createClaim(
  token: string,
  payload: Record<string, unknown>
): Promise<ClaimDetailsResponse> {
  return requestJson<ClaimDetailsResponse>("/claims", {
    method: "POST",
    token,
    body: payload
  });
}

export function updateClaim(
  token: string,
  claimId: number,
  payload: Record<string, unknown>
): Promise<ClaimDetailsResponse> {
  return requestJson<ClaimDetailsResponse>(`/claims/${claimId}`, {
    method: "PATCH",
    token,
    body: payload
  });
}

export function transitionClaimStatus(
  token: string,
  claimId: number,
  payload: { new_status: string; reason: string }
): Promise<ClaimDetailsResponse> {
  return requestJson<ClaimDetailsResponse>(`/claims/${claimId}/status`, {
    method: "POST",
    token,
    body: payload
  });
}

export function assignClaimInvestigator(
  token: string,
  claimId: number,
  payload: { investigator_id: number; priority?: string }
): Promise<ClaimDetailsResponse> {
  return requestJson<ClaimDetailsResponse>(`/claims/${claimId}/assign`, {
    method: "POST",
    token,
    body: payload
  });
}

export function evaluateClaimRules(
  token: string,
  claimId: number
): Promise<ClaimEvaluationResponse> {
  return requestJson<ClaimEvaluationResponse>(`/claims/${claimId}/evaluate`, {
    method: "POST",
    token
  });
}

export function evaluateClaimAnomaly(
  token: string,
  claimId: number
): Promise<ClaimAnomalyResponse> {
  return requestJson<ClaimAnomalyResponse>(`/claims/${claimId}/anomaly-evaluate`, {
    method: "POST",
    token
  });
}
