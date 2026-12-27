import { ApiError, getApiBaseUrl, requestJson } from "./api";
import type {
  ClaimDocumentItem,
  DocumentInconsistencyItem,
  ExtractedFieldItem,
} from "../types/documents";

export function fetchClaimDocuments(
  token: string,
  claimId: number
): Promise<{ items: ClaimDocumentItem[] }> {
  return requestJson<{ items: ClaimDocumentItem[] }>(`/claims/${claimId}/documents`, {
    method: "GET",
    token,
  });
}

export async function uploadClaimDocument(
  token: string,
  claimId: number,
  file: File,
  documentType: string
): Promise<ClaimDocumentItem> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("document_type", documentType);

  const url = `${getApiBaseUrl().replace(/\/+$/, "")}/claims/${claimId}/documents`;
  const response = await fetch(url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    body: formData,
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new ApiError(
      (payload as { error?: string }).error || "Document upload failed.",
      response.status
    );
  }
  return payload as ClaimDocumentItem;
}

export function fetchDocumentDetail(
  token: string,
  claimId: number,
  docId: number
): Promise<ClaimDocumentItem> {
  return requestJson<ClaimDocumentItem>(`/claims/${claimId}/documents/${docId}`, {
    method: "GET",
    token,
  });
}

export function runDocumentOcr(
  token: string,
  claimId: number,
  docId: number
): Promise<ClaimDocumentItem> {
  return requestJson<ClaimDocumentItem>(`/claims/${claimId}/documents/${docId}/ocr`, {
    method: "POST",
    token,
  });
}

export function runDocumentAiExtraction(
  token: string,
  claimId: number,
  docId: number
): Promise<ClaimDocumentItem> {
  return requestJson<ClaimDocumentItem>(`/claims/${claimId}/documents/${docId}/extract`, {
    method: "POST",
    token,
  });
}

export function markDocumentReviewed(
  token: string,
  claimId: number,
  docId: number
): Promise<ClaimDocumentItem> {
  return requestJson<ClaimDocumentItem>(`/claims/${claimId}/documents/${docId}/review`, {
    method: "POST",
    token,
  });
}

export function verifyExtractedField(
  token: string,
  claimId: number,
  fieldId: number,
  action: "verify" | "reject",
  reason?: string
): Promise<ExtractedFieldItem> {
  return requestJson<ExtractedFieldItem>(
    `/claims/${claimId}/documents/fields/${fieldId}/verify`,
    {
      method: "POST",
      token,
      body: { action, reason },
    }
  );
}

export function correctExtractedField(
  token: string,
  claimId: number,
  fieldId: number,
  correctedValue: string,
  reason: string
): Promise<ExtractedFieldItem> {
  return requestJson<ExtractedFieldItem>(
    `/claims/${claimId}/documents/fields/${fieldId}`,
    {
      method: "PATCH",
      token,
      body: { corrected_value: correctedValue, reason },
    }
  );
}

export function compareClaimDocuments(
  token: string,
  claimId: number
): Promise<{
  claim_id: number;
  documents_compared: number;
  items: DocumentInconsistencyItem[];
  disclaimer: string;
}> {
  return requestJson(`/claims/${claimId}/documents/compare`, {
    method: "POST",
    token,
  });
}

export function fetchClaimInconsistencies(
  token: string,
  claimId: number
): Promise<{ claim_id: number; items: DocumentInconsistencyItem[] }> {
  return requestJson(`/claims/${claimId}/documents/inconsistencies`, {
    method: "GET",
    token,
  });
}

export function resolveClaimInconsistency(
  token: string,
  claimId: number,
  incId: number,
  resolutionStatus: "resolved" | "dismissed",
  resolutionNote?: string
): Promise<DocumentInconsistencyItem> {
  return requestJson<DocumentInconsistencyItem>(
    `/claims/${claimId}/documents/inconsistencies/${incId}/resolve`,
    {
      method: "POST",
      token,
      body: { resolution_status: resolutionStatus, resolution_note: resolutionNote },
    }
  );
}
