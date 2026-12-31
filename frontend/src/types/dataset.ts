import type { UUID } from "./common";

export type DatasetFormat = "csv" | "json" | "jsonl";

export interface Dataset {
  id: UUID;
  name: string;
  description: string | null;
  format: DatasetFormat;
  file_path: string;
  file_size_bytes: number;
  row_count: number;
  content_hash: string;
  tags: string[];
  metadata_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface DatasetItem {
  id: UUID;
  dataset_id: UUID;
  position: number;
  prompt: string;
  expected_answer: string | null;
  context: string | null;
  category: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}
