import type { UUID } from "./common";

export type ExperimentType = "testing" | "benchmark" | "red_team" | "comparison";

export type ExperimentStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export type RunStatus = "pending" | "running" | "completed" | "failed";

export type ExperimentModelRole = "baseline" | "candidate" | "subject";

export interface ExperimentModelLink {
  id: UUID;
  experiment_id: UUID;
  model_id: UUID;
  role: ExperimentModelRole | null;
  created_at: string;
  updated_at: string;
}

export interface ExperimentRunCounts {
  pending: number;
  running: number;
  completed: number;
  failed: number;
  total: number;
}

export interface Experiment {
  id: UUID;
  name: string;
  description: string | null;
  experiment_type: ExperimentType;
  status: ExperimentStatus;
  dataset_id: UUID | null;
  dataset_hash: string | null;
  prompt_template: string | null;
  config_json: Record<string, unknown>;
  started_at: string | null;
  completed_at: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExperimentDetail extends Experiment {
  models: ExperimentModelLink[];
  run_counts: ExperimentRunCounts;
}

export interface ExperimentCreate {
  name: string;
  description?: string | null;
  experiment_type: ExperimentType;
  dataset_id?: UUID | null;
  dataset_hash?: string | null;
  prompt_template?: string | null;
  config_json?: Record<string, unknown>;
  model_ids: UUID[];
  model_roles?: Record<UUID, ExperimentModelRole>;
  prompts?: string[];
}

export interface ExperimentDispatchResponse {
  experiment_id: UUID;
  status: ExperimentStatus;
  message: string;
}

export interface ExperimentRun {
  id: UUID;
  experiment_id: UUID;
  model_id: UUID;
  dataset_item_id: UUID | null;
  prompt_rendered: string;
  response_text: string | null;
  status: RunStatus;
  latency_ms: number | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  total_tokens: number | null;
  error_message: string | null;
  raw_metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}
