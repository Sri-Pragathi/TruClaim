import { requestJson } from "./api";
import type {
  AuthResponse,
  LoginPayload,
  MeResponse,
  RegisterPayload
} from "../types/auth";

export function loginUser(payload: LoginPayload): Promise<AuthResponse> {
  return requestJson<AuthResponse>("/auth/login", {
    method: "POST",
    body: payload
  });
}

export function registerUser(payload: RegisterPayload): Promise<AuthResponse> {
  return requestJson<AuthResponse>("/auth/register", {
    method: "POST",
    body: payload
  });
}

export function fetchCurrentUser(token: string): Promise<MeResponse> {
  return requestJson<MeResponse>("/auth/me", {
    method: "GET",
    token
  });
}

export function logoutUser(token: string): Promise<{ status: string; message: string }> {
  return requestJson<{ status: string; message: string }>("/auth/logout", {
    method: "POST",
    token
  });
}
