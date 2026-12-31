/**
 * Shared typed API client for AgentProof backend communication.
 * All network requests MUST flow through this module (no raw fetch inside components).
 */

import type { ApiErrorResponse, HealthResponse } from "@/types";

const API_BASE_URL: string = (
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1"
).replace(/\/+$/, "");

export class ApiError extends Error {
  public readonly status: number;
  public readonly errorCode: string;
  public readonly detail: string;

  constructor(status: number, errorCode: string, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.errorCode = errorCode;
    this.detail = detail;
  }
}

export type QueryParamValue = string | number | boolean | null | undefined;

export function buildQueryString(params?: Record<string, QueryParamValue>): string {
  if (!params) {
    return "";
  }
  const searchParams = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      searchParams.append(key, String(value));
    }
  }
  const encoded = searchParams.toString();
  return encoded ? `?${encoded}` : "";
}

async function parseErrorResponse(response: Response): Promise<ApiError> {
  const fallbackDetail = `Request failed with status ${response.status}`;
  try {
    const body = (await response.json()) as Partial<ApiErrorResponse>;
    const detail = typeof body.detail === "string" ? body.detail : fallbackDetail;
    const errorCode =
      typeof body.error_code === "string" ? body.error_code : "HTTP_ERROR";
    return new ApiError(response.status, errorCode, detail);
  } catch {
    return new ApiError(response.status, "HTTP_ERROR", fallbackDetail);
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  isFormData = false
): Promise<T> {
  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
  const headers = new Headers(options.headers);
  if (!isFormData && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      headers,
    });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Unable to reach the AgentProof API.";
    throw new ApiError(0, "NETWORK_ERROR", message);
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export function apiGet<T>(
  path: string,
  params?: Record<string, QueryParamValue>
): Promise<T> {
  return request<T>(`${path}${buildQueryString(params)}`, { method: "GET" });
}

export function apiPost<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
}

export function apiPatch<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: "PATCH",
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
}

export function apiDelete<T = void>(path: string): Promise<T> {
  return request<T>(path, { method: "DELETE" });
}

export function apiUpload<T>(path: string, formData: FormData): Promise<T> {
  return request<T>(
    path,
    {
      method: "POST",
      body: formData,
    },
    true
  );
}

export function getHealth(): Promise<HealthResponse> {
  return apiGet<HealthResponse>("/health");
}

export async function apiDownloadBlob(
  path: string
): Promise<{ blob: Blob; filename: string | null }> {
  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
  let response: Response;
  try {
    response = await fetch(url, { method: "GET" });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Unable to reach the AgentProof API.";
    throw new ApiError(0, "NETWORK_ERROR", message);
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = disposition.match(/filename="?([^";]+)"?/i);
  const filename = match ? match[1] : null;
  const blob = await response.blob();
  return { blob, filename };
}
