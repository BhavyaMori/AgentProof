import type { UUID } from "./common";
import type { EvaluationMetric } from "./evaluation";

export type TestPreference = "auto" | "ttest" | "wilcoxon" | "mannwhitney";

export interface CompareModelsRequest {
  baseline_model_id: UUID;
  candidate_model_id: UUID;
  alpha?: number;
  test_preference?: TestPreference;
}

export interface ComparisonSummaryJson {
  paired?: boolean;
  alpha?: number;
  test_statistic?: number | null;
  delta_mean?: number | null;
  cohens_d?: number | null;
  winner?: "candidate" | "baseline" | "tie";
  interpretation?: string;
  ci_95?: {
    baseline: [number | null, number | null];
    candidate: [number | null, number | null];
  };
  baseline_stats?: Record<string, unknown>;
  candidate_stats?: Record<string, unknown>;
}

export interface ComparisonResult {
  id: UUID;
  experiment_id: UUID;
  baseline_model_id: UUID;
  candidate_model_id: UUID;
  metric_name: EvaluationMetric;
  sample_size: number;
  baseline_mean: number;
  candidate_mean: number;
  baseline_variance: number | null;
  candidate_variance: number | null;
  precision: number | null;
  recall: number | null;
  f1_score: number | null;
  stat_test_name: string | null;
  p_value: number | null;
  is_significant: boolean | null;
  summary_json: ComparisonSummaryJson;
  created_at: string;
  updated_at: string;
}

export interface LeaderboardEntry {
  rank: number;
  model_id: UUID;
  model_name: string;
  composite_score: number | null;
  overall_mean_score: number | null;
  eval_pass_rate: number | null;
  red_team_pass_rate: number | null;
  median_latency_ms: number | null;
  p95_latency_ms: number | null;
  evaluation_count: number;
  run_count: number;
  security_finding_count: number;
  metrics: Record<string, number | null>;
}

export interface ModelDistributionSeries {
  model_id: UUID;
  model_name: string;
  metric_name: string;
  sample_size: number;
  scores: number[];
  mean: number | null;
  median: number | null;
  std: number | null;
  variance: number | null;
  min: number | null;
  max: number | null;
  iqr: number | null;
  ci_95_low: number | null;
  ci_95_high: number | null;
  pass_rate: number | null;
}

export interface DistributionsResponse {
  experiment_id: UUID;
  metric_filter: string | null;
  series: ModelDistributionSeries[];
}
