import { apiDelete, apiGet, apiUpload } from "./api";
import type {
  Dataset,
  DatasetItem,
  PaginatedResponse,
  PaginationParams,
  UUID,
} from "@/types";

export interface ListDatasetsParams extends PaginationParams {
  search?: string;
  tag?: string;
}

export interface ListDatasetItemsParams extends PaginationParams {
  category?: string;
}

export interface UploadDatasetPayload {
  file: File;
  name: string;
  description?: string;
  tags?: string;
}

export function listDatasets(
  params?: ListDatasetsParams
): Promise<PaginatedResponse<Dataset>> {
  return apiGet<PaginatedResponse<Dataset>>("/datasets", {
    limit: params?.limit,
    offset: params?.offset,
    search: params?.search,
    tag: params?.tag,
  });
}

export function getDataset(datasetId: UUID): Promise<Dataset> {
  return apiGet<Dataset>(`/datasets/${datasetId}`);
}

export function listDatasetItems(
  datasetId: UUID,
  params?: ListDatasetItemsParams
): Promise<PaginatedResponse<DatasetItem>> {
  return apiGet<PaginatedResponse<DatasetItem>>(`/datasets/${datasetId}/items`, {
    limit: params?.limit,
    offset: params?.offset,
    category: params?.category,
  });
}

export function uploadDataset(payload: UploadDatasetPayload): Promise<Dataset> {
  const formData = new FormData();
  formData.append("file", payload.file);
  formData.append("name", payload.name);
  if (payload.description) {
    formData.append("description", payload.description);
  }
  if (payload.tags) {
    formData.append("tags", payload.tags);
  }
  return apiUpload<Dataset>("/datasets/upload", formData);
}

export function deleteDataset(datasetId: UUID): Promise<void> {
  return apiDelete<void>(`/datasets/${datasetId}`);
}
