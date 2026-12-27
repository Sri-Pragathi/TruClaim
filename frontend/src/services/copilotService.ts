import { requestJson } from "./api";
import type {
  CopilotConversationItem,
  CopilotMessageItem,
  CopilotStructuredResponse,
} from "../types/copilot";

export function fetchCopilotConversations(
  token: string,
  claimId: number
): Promise<{ items: CopilotConversationItem[] }> {
  return requestJson(`/claims/${claimId}/copilot/conversations`, {
    method: "GET",
    token,
  });
}

export function createCopilotConversation(
  token: string,
  claimId: number,
  title?: string
): Promise<CopilotConversationItem> {
  return requestJson(`/claims/${claimId}/copilot/conversations`, {
    method: "POST",
    token,
    body: title ? { title } : {},
  });
}

export function fetchCopilotConversationDetail(
  token: string,
  claimId: number,
  convId: number
): Promise<CopilotConversationItem> {
  return requestJson(`/claims/${claimId}/copilot/conversations/${convId}`, {
    method: "GET",
    token,
  });
}

export function archiveCopilotConversation(
  token: string,
  claimId: number,
  convId: number
): Promise<{ archived: boolean; id: number }> {
  return requestJson(`/claims/${claimId}/copilot/conversations/${convId}`, {
    method: "DELETE",
    token,
  });
}

export function sendCopilotMessage(
  token: string,
  claimId: number,
  convId: number,
  message: string
): Promise<{
  conversation_id: number;
  user_message: CopilotMessageItem;
  assistant_message: CopilotMessageItem;
}> {
  return requestJson(`/claims/${claimId}/copilot/conversations/${convId}/messages`, {
    method: "POST",
    token,
    body: { message },
  });
}

export function fetchCopilotSuggestions(
  token: string,
  claimId: number
): Promise<{ claim_id: number; questions: string[] }> {
  return requestJson(`/claims/${claimId}/copilot/suggestions`, {
    method: "GET",
    token,
  });
}

export function generateCopilotSummary(
  token: string,
  claimId: number
): Promise<{
  claim_id: number;
  claim_number: string;
  citations_validated: boolean;
  model_name: string;
  summary: CopilotStructuredResponse;
}> {
  return requestJson(`/claims/${claimId}/copilot/summary`, {
    method: "POST",
    token,
  });
}
