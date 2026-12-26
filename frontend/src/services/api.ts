import type { HealthResponse } from "../types/health";

const DEFAULT_API_BASE_URL = "http://localhost:5000/api/v1";

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL as string | undefined;
  return (configured && configured.trim()) || DEFAULT_API_BASE_URL;
}

export class ApiError extends Error {
  readonly statusCode: number;

  constructor(message: string, statusCode: number) {
    super(message);
    this.name = "ApiError";
    this.statusCode = statusCode;
  }
}

async function requestJson<T>(path: string): Promise<T> {
  const url = `${getApiBaseUrl().replace(/\/+$/, "")}${path}`;
  const response = await fetch(url, {
    headers: {
      Accept: "application/json"
    }
  });

  const data = (await response.json()) as T & { message?: string };
  if (!response.ok) {
    throw new ApiError(
      data.message ?? `Request failed with status ${response.status}`,
      response.status
    );
  }
  return data;
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health");
}

export function fetchReadiness(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health/ready");
}
