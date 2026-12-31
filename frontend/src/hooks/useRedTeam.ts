import { useEffect, useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getRedTeamSummary,
  listRedTeamFindings,
  listRedTeamSuites,
  listSecurityAdapters,
  runRedTeamSuites,
  type ListRedTeamFindingsParams,
} from "@/services/redTeam";
import type { RunRedTeamRequest, UUID } from "@/types";

export const redTeamKeys = {
  suites: ["redTeam", "suites"] as const,
  adapters: ["redTeam", "adapters"] as const,
  findings: (experimentId: UUID, params?: ListRedTeamFindingsParams) =>
    ["redTeam", experimentId, "findings", params ?? {}] as const,
  summary: (experimentId: UUID) =>
    ["redTeam", experimentId, "summary"] as const,
};

export function useRedTeamSuites() {
  return useQuery({
    queryKey: redTeamKeys.suites,
    queryFn: listRedTeamSuites,
    staleTime: 60_000,
  });
}

export function useSecurityAdapters() {
  return useQuery({
    queryKey: redTeamKeys.adapters,
    queryFn: listSecurityAdapters,
    staleTime: 60_000,
  });
}

export function useRunRedTeam(experimentId: UUID | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: RunRedTeamRequest) =>
      runRedTeamSuites(experimentId as UUID, payload),
    onSuccess: () => {
      if (experimentId) {
        void queryClient.invalidateQueries({
          queryKey: ["redTeam", experimentId],
        });
      }
    },
  });
}

export function useRedTeamFindings(
  experimentId: UUID | null,
  params?: ListRedTeamFindingsParams,
  poll = false
) {
  const queryClient = useQueryClient();
  const prevPollRef = useRef(poll);

  useEffect(() => {
    if (prevPollRef.current && !poll && experimentId) {
      void queryClient.invalidateQueries({
        queryKey: ["redTeam", experimentId],
      });
    }
    prevPollRef.current = poll;
  }, [poll, experimentId, queryClient]);

  return useQuery({
    queryKey: experimentId
      ? redTeamKeys.findings(experimentId, params)
      : ["redTeam", "none", "findings"],
    queryFn: () => listRedTeamFindings(experimentId as UUID, params),
    enabled: Boolean(experimentId),
    refetchInterval: poll ? 3000 : false,
  });
}

export function useRedTeamSummary(experimentId: UUID | null, poll = false) {
  const queryClient = useQueryClient();
  const prevPollRef = useRef(poll);

  useEffect(() => {
    if (prevPollRef.current && !poll && experimentId) {
      void queryClient.invalidateQueries({
        queryKey: redTeamKeys.summary(experimentId),
      });
    }
    prevPollRef.current = poll;
  }, [poll, experimentId, queryClient]);

  return useQuery({
    queryKey: experimentId
      ? redTeamKeys.summary(experimentId)
      : ["redTeam", "none", "summary"],
    queryFn: () => getRedTeamSummary(experimentId as UUID),
    enabled: Boolean(experimentId),
    refetchInterval: poll ? 3000 : false,
  });
}
