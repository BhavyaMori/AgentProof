import type { UUID } from "./common";

export type EvaluationMetric =
  | "accuracy"
  | "relevance"
  | "consistency"
  | "completeness"
  | "hallucination"
  | "instruction_following"
  | "tool_use"
  | "safety";

export type ToolAdapter =
  | "internal"
  | "promptfoo"
  | "garak"
  | "pyrit"
  | "llama_guard"
  | "inspect_ai"
  | "lm_eval";

export interface EvaluationResult {
  id: UUID;
  experiment_run_id: UUID;
  evaluator_name: string;
  tool_adapter: ToolAdapter;
  metric_name: EvaluationMetric;
  score: number | null;
  passed: boolean | null;
  rationale: string | null;
  evidence_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface EvaluatorInfo {
  name: string;
  metric: string;
  tool_adapter: string;
  available: boolean;
  requires_judge_model: boolean;
  description: string;
  reason: string | null;
}

export interface EvaluateExperimentRequest {
  evaluator_names: string[];
  judge_model_id?: UUID | null;
  threshold?: number;
}

export interface EvaluateExperimentDispatchResponse {
  experiment_id: UUID;
  evaluator_names: string[];
  message: string;
}

export interface MetricSummaryItem {
  metric_name: string;
  count: number;
  mean_score: number;
  min_score: number;
  max_score: number;
  pass_rate: number;
}

export interface ModelMetricsSummary {
  model_id: UUID;
  model_name: string;
  overall_mean_score: number;
  total_evaluations: number;
  metrics: MetricSummaryItem[];
}

export interface ExperimentMetricsSummary {
  experiment_id: UUID;
  metric_direction: string;
  total_evaluations: number;
  overall_mean_score: number | null;
  models: ModelMetricsSummary[];
}
