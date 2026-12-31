import { apiDelete, apiGet, apiPatch, apiPost } from "./api";
import type {
  LLMModel,
  LLMModelCreate,
  LLMModelUpdate,
  ModelProvider,
  PaginatedResponse,
  PaginationParams,
  UUID,
} from "@/types";

export interface ListModelsParams extends PaginationParams {
  provider?: ModelProvider;
  is_active?: boolean;
  search?: string;
}

export function listModels(
  params?: ListModelsParams
): Promise<PaginatedResponse<LLMModel>> {
  return apiGet<PaginatedResponse<LLMModel>>("/models", {
    limit: params?.limit,
    offset: params?.offset,
    provider: params?.provider,
    is_active: params?.is_active,
    search: params?.search,
  });
}

export function getModel(modelId: UUID): Promise<LLMModel> {
  return apiGet<LLMModel>(`/models/${modelId}`);
}

export function createModel(payload: LLMModelCreate): Promise<LLMModel> {
  return apiPost<LLMModel>("/models", payload);
}

export function updateModel(
  modelId: UUID,
  payload: LLMModelUpdate
): Promise<LLMModel> {
  return apiPatch<LLMModel>(`/models/${modelId}`, payload);
}

export function deleteModel(modelId: UUID): Promise<void> {
  return apiDelete<void>(`/models/${modelId}`);
}
