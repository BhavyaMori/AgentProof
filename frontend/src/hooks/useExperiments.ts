import { useEffect, useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  cancelExperiment,
  createExperiment,
  deleteExperiment,
  getExperiment,
  listExperimentRuns,
  listExperiments,
  runExperiment,
  type ListExperimentRunsParams,
  type ListExperimentsParams,
} from "@/services/experiments";
import type { ExperimentCreate, UUID } from "@/types";

const ACTIVE_STATUSES = new Set(["pending", "running"]);

export const experimentKeys = {
  all: ["experiments"] as const,
  list: (params?: ListExperimentsParams) =>
    ["experiments", "list", params ?? {}] as const,
  detail: (id: UUID) => ["experiments", "detail", id] as const,
  runs: (id: UUID, params?: ListExperimentRunsParams) =>
    ["experiments", id, "runs", params ?? {}] as const,
};

export function useExperiments(params?: ListExperimentsParams) {
  return useQuery({
    queryKey: experimentKeys.list(params),
    queryFn: () => listExperiments(params),
    refetchInterval: (query) => {
      const items = query.state.data?.items ?? [];
      return items.some((exp) => ACTIVE_STATUSES.has(exp.status)) ? 3000 : false;
    },
  });
}

export function useExperiment(experimentId: UUID | null) {
  return useQuery({
    queryKey: experimentId
      ? experimentKeys.detail(experimentId)
      : ["experiments", "detail", "none"],
    queryFn: () => getExperiment(experimentId as UUID),
    enabled: Boolean(experimentId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && ACTIVE_STATUSES.has(status) ? 3000 : false;
    },
  });
}

export function useExperimentRuns(
  experimentId: UUID | null,
  params?: ListExperimentRunsParams,
  pollActive = false
) {
  const queryClient = useQueryClient();
  const prevPollActiveRef = useRef(pollActive);

  useEffect(() => {
    if (prevPollActiveRef.current && !pollActive && experimentId) {
      void queryClient.invalidateQueries({
        queryKey: ["experiments", experimentId, "runs"],
      });
    }
    prevPollActiveRef.current = pollActive;
  }, [pollActive, experimentId, queryClient]);

  return useQuery({
    queryKey: experimentId
      ? experimentKeys.runs(experimentId, params)
      : ["experiments", "none", "runs"],
    queryFn: () => listExperimentRuns(experimentId as UUID, params),
    enabled: Boolean(experimentId),
    refetchInterval: pollActive ? 3000 : false,
  });
}

export function useCreateExperiment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ExperimentCreate) => createExperiment(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: experimentKeys.all });
    },
  });
}

export function useRunExperiment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: UUID) => runExperiment(id),
    onSuccess: (_data, id) => {
      void queryClient.invalidateQueries({ queryKey: experimentKeys.detail(id) });
      void queryClient.invalidateQueries({ queryKey: experimentKeys.all });
    },
  });
}

export function useCancelExperiment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: UUID) => cancelExperiment(id),
    onSuccess: (_data, id) => {
      void queryClient.invalidateQueries({ queryKey: experimentKeys.detail(id) });
      void queryClient.invalidateQueries({ queryKey: experimentKeys.all });
    },
  });
}

export function useDeleteExperiment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: UUID) => deleteExperiment(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: experimentKeys.all });
    },
  });
}
