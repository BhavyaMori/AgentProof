import { apiDelete, apiGet, apiPost } from "./api";
import type {
  Experiment,
  ExperimentCreate,
  ExperimentDetail,
  ExperimentDispatchResponse,
  ExperimentRun,
  ExperimentStatus,
  ExperimentType,
  PaginatedResponse,
  PaginationParams,
  RunStatus,
  UUID,
} from "@/types";

export interface ListExperimentsParams extends PaginationParams {
  status?: ExperimentStatus;
  experiment_type?: ExperimentType;
  dataset_id?: UUID;
}

export interface ListExperimentRunsParams extends PaginationParams {
  model_id?: UUID;
  status?: RunStatus;
}

export function listExperiments(
  params?: ListExperimentsParams
): Promise<PaginatedResponse<Experiment>> {
  return apiGet<PaginatedResponse<Experiment>>("/experiments", {
    limit: params?.limit,
    offset: params?.offset,
    status: params?.status,
    experiment_type: params?.experiment_type,
    dataset_id: params?.dataset_id,
  });
}

export function getExperiment(experimentId: UUID): Promise<ExperimentDetail> {
  return apiGet<ExperimentDetail>(`/experiments/${experimentId}`);
}

export function createExperiment(payload: ExperimentCreate): Promise<ExperimentDetail> {
  return apiPost<ExperimentDetail>("/experiments", payload);
}

export function runExperiment(experimentId: UUID): Promise<ExperimentDispatchResponse> {
  return apiPost<ExperimentDispatchResponse>(`/experiments/${experimentId}/run`);
}

export function cancelExperiment(experimentId: UUID): Promise<ExperimentDetail> {
  return apiPost<ExperimentDetail>(`/experiments/${experimentId}/cancel`);
}

export function listExperimentRuns(
  experimentId: UUID,
  params?: ListExperimentRunsParams
): Promise<PaginatedResponse<ExperimentRun>> {
  return apiGet<PaginatedResponse<ExperimentRun>>(
    `/experiments/${experimentId}/runs`,
    {
      limit: params?.limit,
      offset: params?.offset,
      model_id: params?.model_id,
      status: params?.status,
    }
  );
}

export function deleteExperiment(experimentId: UUID): Promise<void> {
  return apiDelete<void>(`/experiments/${experimentId}`);
}
