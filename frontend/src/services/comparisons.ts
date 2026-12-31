import { apiGet, apiPost } from "./api";
import type {
  CompareModelsRequest,
  ComparisonResult,
  DistributionsResponse,
  EvaluationMetric,
  LeaderboardEntry,
  PaginatedResponse,
  PaginationParams,
  UUID,
} from "@/types";

export interface ListComparisonsParams extends PaginationParams {
  metric_name?: EvaluationMetric;
}

export function compareExperimentModels(
  experimentId: UUID,
  payload: CompareModelsRequest
): Promise<ComparisonResult[]> {
  return apiPost<ComparisonResult[]>(
    `/comparisons/experiments/${experimentId}`,
    payload
  );
}

export function listComparisons(
  experimentId: UUID,
  params?: ListComparisonsParams
): Promise<PaginatedResponse<ComparisonResult>> {
  return apiGet<PaginatedResponse<ComparisonResult>>(
    `/comparisons/experiments/${experimentId}`,
    {
      limit: params?.limit,
      offset: params?.offset,
      metric_name: params?.metric_name,
    }
  );
}

export function getExperimentLeaderboard(
  experimentId: UUID
): Promise<LeaderboardEntry[]> {
  return apiGet<LeaderboardEntry[]>(
    `/comparisons/experiments/${experimentId}/leaderboard`
  );
}

export function getExperimentDistributions(
  experimentId: UUID,
  metricName?: EvaluationMetric
): Promise<DistributionsResponse> {
  return apiGet<DistributionsResponse>(
    `/comparisons/experiments/${experimentId}/distributions`,
    {
      metric_name: metricName,
    }
  );
}
