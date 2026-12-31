import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  deleteDataset,
  listDatasetItems,
  listDatasets,
  uploadDataset,
  type ListDatasetItemsParams,
  type ListDatasetsParams,
  type UploadDatasetPayload,
} from "@/services/datasets";
import type { UUID } from "@/types";

export const datasetKeys = {
  all: ["datasets"] as const,
  list: (params?: ListDatasetsParams) => ["datasets", "list", params ?? {}] as const,
  items: (datasetId: UUID, params?: ListDatasetItemsParams) =>
    ["datasets", datasetId, "items", params ?? {}] as const,
};

export function useDatasets(params?: ListDatasetsParams) {
  return useQuery({
    queryKey: datasetKeys.list(params),
    queryFn: () => listDatasets(params),
  });
}

export function useDatasetItems(
  datasetId: UUID | null,
  params?: ListDatasetItemsParams
) {
  return useQuery({
    queryKey: datasetId
      ? datasetKeys.items(datasetId, params)
      : ["datasets", "none", "items"],
    queryFn: () => listDatasetItems(datasetId as UUID, params),
    enabled: Boolean(datasetId),
  });
}

export function useUploadDataset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: UploadDatasetPayload) => uploadDataset(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: datasetKeys.all });
    },
  });
}

export function useDeleteDataset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: UUID) => deleteDataset(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: datasetKeys.all });
    },
  });
}
