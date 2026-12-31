import { apiGet, apiPost } from "./api";
import type {
  EvaluateExperimentDispatchResponse,
  EvaluateExperimentRequest,
  EvaluationMetric,
  EvaluationResult,
  EvaluatorInfo,
  ExperimentMetricsSummary,
  PaginatedResponse,
  PaginationParams,
  UUID,
} from "@/types";

export interface ListEvaluationsParams extends PaginationParams {
  model_id?: UUID;
  metric_name?: EvaluationMetric;
  passed?: boolean;
}

export function listEvaluators(): Promise<EvaluatorInfo[]> {
  return apiGet<EvaluatorInfo[]>("/benchmarks/evaluators");
}

export function evaluateExperiment(
  experimentId: UUID,
  payload: EvaluateExperimentRequest
): Promise<EvaluateExperimentDispatchResponse> {
  return apiPost<EvaluateExperimentDispatchResponse>(
    `/benchmarks/experiments/${experimentId}/evaluate`,
    payload
  );
}

export function listEvaluations(
  experimentId: UUID,
  params?: ListEvaluationsParams
): Promise<PaginatedResponse<EvaluationResult>> {
  return apiGet<PaginatedResponse<EvaluationResult>>(
    `/benchmarks/experiments/${experimentId}/evaluations`,
    {
      limit: params?.limit,
      offset: params?.offset,
      model_id: params?.model_id,
      metric_name: params?.metric_name,
      passed: params?.passed,
    }
  );
}

export function getExperimentMetricsSummary(
  experimentId: UUID
): Promise<ExperimentMetricsSummary> {
  return apiGet<ExperimentMetricsSummary>(
    `/benchmarks/experiments/${experimentId}/summary`
  );
}
