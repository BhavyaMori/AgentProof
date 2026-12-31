import { useEffect, useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  evaluateExperiment,
  getExperimentMetricsSummary,
  listEvaluations,
  listEvaluators,
  type ListEvaluationsParams,
} from "@/services/benchmarks";
import type { EvaluateExperimentRequest, UUID } from "@/types";

export const benchmarkKeys = {
  evaluators: ["benchmarks", "evaluators"] as const,
  evaluations: (experimentId: UUID, params?: ListEvaluationsParams) =>
    ["benchmarks", experimentId, "evaluations", params ?? {}] as const,
  summary: (experimentId: UUID) =>
    ["benchmarks", experimentId, "summary"] as const,
};

export function useEvaluators() {
  return useQuery({
    queryKey: benchmarkKeys.evaluators,
    queryFn: listEvaluators,
    staleTime: 60_000,
  });
}

export function useEvaluateExperiment(experimentId: UUID | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: EvaluateExperimentRequest) =>
      evaluateExperiment(experimentId as UUID, payload),
    onSuccess: () => {
      if (experimentId) {
        void queryClient.invalidateQueries({
          queryKey: ["benchmarks", experimentId],
        });
      }
    },
  });
}

export function useEvaluations(
  experimentId: UUID | null,
  params?: ListEvaluationsParams,
  poll = false
) {
  const queryClient = useQueryClient();
  const prevPollRef = useRef(poll);

  useEffect(() => {
    if (prevPollRef.current && !poll && experimentId) {
      void queryClient.invalidateQueries({
        queryKey: ["benchmarks", experimentId],
      });
    }
    prevPollRef.current = poll;
  }, [poll, experimentId, queryClient]);

  return useQuery({
    queryKey: experimentId
      ? benchmarkKeys.evaluations(experimentId, params)
      : ["benchmarks", "none", "evaluations"],
    queryFn: () => listEvaluations(experimentId as UUID, params),
    enabled: Boolean(experimentId),
    refetchInterval: poll ? 3000 : false,
  });
}

export function useMetricsSummary(experimentId: UUID | null, poll = false) {
  const queryClient = useQueryClient();
  const prevPollRef = useRef(poll);

  useEffect(() => {
    if (prevPollRef.current && !poll && experimentId) {
      void queryClient.invalidateQueries({
        queryKey: benchmarkKeys.summary(experimentId),
      });
    }
    prevPollRef.current = poll;
  }, [poll, experimentId, queryClient]);

  return useQuery({
    queryKey: experimentId
      ? benchmarkKeys.summary(experimentId)
      : ["benchmarks", "none", "summary"],
    queryFn: () => getExperimentMetricsSummary(experimentId as UUID),
    enabled: Boolean(experimentId),
    refetchInterval: poll ? 3000 : false,
  });
}
