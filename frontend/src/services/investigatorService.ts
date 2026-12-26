import { requestJson } from "./api";
import type { InvestigatorDashboardResponse } from "../types/investigator";

export function fetchInvestigatorDashboard(
  token: string
): Promise<InvestigatorDashboardResponse> {
  return requestJson<InvestigatorDashboardResponse>("/investigator/dashboard", {
    method: "GET",
    token
  });
}
