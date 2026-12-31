import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createModel,
  deleteModel,
  listModels,
  updateModel,
  type ListModelsParams,
} from "@/services/models";
import type { LLMModelCreate, LLMModelUpdate, UUID } from "@/types";

export const modelKeys = {
  all: ["models"] as const,
  list: (params?: ListModelsParams) => ["models", "list", params ?? {}] as const,
};

export function useModels(params?: ListModelsParams) {
  return useQuery({
    queryKey: modelKeys.list(params),
    queryFn: () => listModels(params),
  });
}

export function useCreateModel() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: LLMModelCreate) => createModel(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: modelKeys.all });
    },
  });
}

export function useUpdateModel() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: UUID; payload: LLMModelUpdate }) =>
      updateModel(id, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: modelKeys.all });
    },
  });
}

export function useDeleteModel() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: UUID) => deleteModel(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: modelKeys.all });
    },
  });
}
