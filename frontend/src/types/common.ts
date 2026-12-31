/**
 * Shared TypeScript DTO primitives mirroring backend/app/schemas/common.py.
 */

export type UUID = string;

export interface ApiErrorResponse {
  detail: string;
  error_code: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface PaginationParams {
  limit?: number;
  offset?: number;
}

export interface HealthResponse {
  status: string;
  service: string;
  version?: string;
}
