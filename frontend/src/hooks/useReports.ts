import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  deleteReport,
  generateReport,
  getReportFormats,
  listReports,
  type ListReportsParams,
} from "@/services/reports";
import type { ReportGenerateRequest, UUID } from "@/types";

export const reportKeys = {
  all: ["reports"] as const,
  formats: () => ["reports", "formats"] as const,
  list: (params?: ListReportsParams) => ["reports", "list", params ?? {}] as const,
};

export function useReportFormats() {
  return useQuery({
    queryKey: reportKeys.formats(),
    queryFn: () => getReportFormats(),
    staleTime: 60_000,
  });
}

export function useReports(params?: ListReportsParams) {
  return useQuery({
    queryKey: reportKeys.list(params),
    queryFn: () => listReports(params),
  });
}

export function useGenerateReport() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      experimentId,
      payload,
    }: {
      experimentId: UUID;
      payload: ReportGenerateRequest;
    }) => generateReport(experimentId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: reportKeys.all });
    },
  });
}

export function useDeleteReport() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (reportId: UUID) => deleteReport(reportId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: reportKeys.all });
    },
  });
}
