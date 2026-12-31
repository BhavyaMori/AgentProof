/**
 * Shared typed API client for AgentProof backend communication.
 * All requests MUST flow through this module (no raw fetch inside components).
 */

const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export interface ApiErrorEnvelope {
  detail: string;
  error_code: string;
}

export interface HealthResponse {
  status: string;
  service: string;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  });

  if (!response.ok) {
    const fallback: ApiErrorEnvelope = {
      detail: `Request failed with status ${response.status}`,
      error_code: "HTTP_ERROR",
    };
    throw new Error(fallback.detail);
  }

  return (await response.json()) as T;
}

export function getHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health");
}
