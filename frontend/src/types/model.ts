import type { UUID } from "./common";

export type ModelProvider =
  | "huggingface"
  | "openai_compatible"
  | "ollama"
  | "vllm"
  | "local";

export interface LLMModel {
  id: UUID;
  name: string;
  display_name: string;
  provider: ModelProvider;
  model_identifier: string;
  version_checkpoint: string | null;
  api_key_env_var: string | null;
  base_url: string | null;
  default_params: Record<string, unknown>;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface LLMModelCreate {
  name: string;
  display_name: string;
  provider: ModelProvider;
  model_identifier: string;
  version_checkpoint?: string | null;
  api_key_env_var?: string | null;
  base_url?: string | null;
  default_params?: Record<string, unknown>;
  description?: string | null;
  is_active?: boolean;
}

export interface LLMModelUpdate {
  display_name?: string;
  provider?: ModelProvider;
  model_identifier?: string;
  version_checkpoint?: string | null;
  api_key_env_var?: string | null;
  base_url?: string | null;
  default_params?: Record<string, unknown>;
  description?: string | null;
  is_active?: boolean;
}
