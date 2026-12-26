export interface HealthResponse {
  status: string;
  api_version: string;
  database: string;
  environment: string;
}

export type ConnectionState = "loading" | "success" | "error";
