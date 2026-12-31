import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  compareExperimentModels,
  getExperimentDistributions,
  getExperimentLeaderboard,
  listComparisons,
  type ListComparisonsParams,
} from "@/services/comparisons";
import type { CompareModelsRequest, EvaluationMetric, UUID } from "@/types";

export const comparisonKeys = {
  list: (experimentId: UUID, params?: ListComparisonsParams) =>
    ["comparisons", experimentId, "list", params ?? {}] as const,
  leaderboard: (experimentId: UUID) =>
    ["comparisons", experimentId, "leaderboard"] as const,
  distributions: (experimentId: UUID, metricName?: EvaluationMetric) =>
    ["comparisons", experimentId, "distributions", metricName ?? "all"] as const,
};

export function useComparisons(
  experimentId: UUID | null,
  params?: ListComparisonsParams
) {
  return useQuery({
    queryKey: experimentId
      ? comparisonKeys.list(experimentId, params)
      : ["comparisons", "none", "list"],
    queryFn: () => listComparisons(experimentId as UUID, params),
    enabled: Boolean(experimentId),
  });
}

export function useRunComparison(experimentId: UUID | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CompareModelsRequest) =>
      compareExperimentModels(experimentId as UUID, payload),
    onSuccess: () => {
      if (experimentId) {
        void queryClient.invalidateQueries({
          queryKey: ["comparisons", experimentId],
        });
      }
    },
  });
}

export function useLeaderboard(experimentId: UUID | null) {
  return useQuery({
    queryKey: experimentId
      ? comparisonKeys.leaderboard(experimentId)
      : ["comparisons", "none", "leaderboard"],
    queryFn: () => getExperimentLeaderboard(experimentId as UUID),
    enabled: Boolean(experimentId),
  });
}

export function useDistributions(
  experimentId: UUID | null,
  metricName?: EvaluationMetric
) {
  return useQuery({
    queryKey: experimentId
      ? comparisonKeys.distributions(experimentId, metricName)
      : ["comparisons", "none", "distributions"],
    queryFn: () => getExperimentDistributions(experimentId as UUID, metricName),
    enabled: Boolean(experimentId),
  });
}
