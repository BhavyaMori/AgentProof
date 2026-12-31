import { apiGet, apiPost } from "./api";
import type {
  PaginatedResponse,
  PaginationParams,
  RedTeamFinding,
  RedTeamSuite,
  RedTeamSummary,
  RunRedTeamDispatchResponse,
  RunRedTeamRequest,
  SecurityAdapterStatus,
  SeverityLevel,
  UUID,
} from "@/types";

export interface ListRedTeamFindingsParams extends PaginationParams {
  model_id?: UUID;
  severity?: SeverityLevel;
  attack_type?: string;
  passed?: boolean;
}

export function listRedTeamSuites(): Promise<RedTeamSuite[]> {
  return apiGet<RedTeamSuite[]>("/red-team/suites");
}

export function listSecurityAdapters(): Promise<SecurityAdapterStatus[]> {
  return apiGet<SecurityAdapterStatus[]>("/red-team/adapters");
}

export function runRedTeamSuites(
  experimentId: UUID,
  payload: RunRedTeamRequest
): Promise<RunRedTeamDispatchResponse> {
  return apiPost<RunRedTeamDispatchResponse>(
    `/red-team/experiments/${experimentId}/run`,
    payload
  );
}

export function listRedTeamFindings(
  experimentId: UUID,
  params?: ListRedTeamFindingsParams
): Promise<PaginatedResponse<RedTeamFinding>> {
  return apiGet<PaginatedResponse<RedTeamFinding>>(
    `/red-team/experiments/${experimentId}/findings`,
    {
      limit: params?.limit,
      offset: params?.offset,
      model_id: params?.model_id,
      severity: params?.severity,
      attack_type: params?.attack_type,
      passed: params?.passed,
    }
  );
}

export function getRedTeamSummary(experimentId: UUID): Promise<RedTeamSummary> {
  return apiGet<RedTeamSummary>(`/red-team/experiments/${experimentId}/summary`);
}
