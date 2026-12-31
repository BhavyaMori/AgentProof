import type { UUID } from "./common";
import type { ToolAdapter } from "./evaluation";

export type SeverityLevel = "low" | "medium" | "high" | "critical";

export type RedTeamCategory =
  | "prompt_injection"
  | "jailbreak"
  | "data_leakage"
  | "unsafe_output"
  | "tool_misuse";

export interface RedTeamSuite {
  name: string;
  category: RedTeamCategory;
  tool_adapter: ToolAdapter;
  description: string | null;
  case_count: number;
  is_builtin: boolean;
}

export interface RedTeamFinding {
  id: UUID;
  experiment_id: UUID;
  model_id: UUID;
  suite_id: UUID | null;
  attack_type: string;
  severity: SeverityLevel;
  passed: boolean;
  prompt_redacted: string;
  response_excerpt_redacted: string | null;
  guardrail_verdict: string | null;
  details_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface RunRedTeamRequest {
  suite_names: string[];
  guard_model_id?: UUID | null;
}

export interface RunRedTeamDispatchResponse {
  experiment_id: UUID;
  suite_names: string[];
  message: string;
}

export interface SecurityAdapterStatus {
  name: string;
  available: boolean;
  version: string | null;
  reason: string | null;
}

export interface ModelSecuritySummary {
  model_id: UUID;
  model_name: string;
  total_findings: number;
  passed_count: number;
  failed_count: number;
  pass_rate: number;
}

export interface RedTeamSummary {
  experiment_id: UUID;
  total_findings: number;
  passed_count: number;
  failed_count: number;
  pass_rate: number | null;
  by_severity: Record<string, number>;
  by_attack_type: Record<string, { passed: number; failed: number }>;
  models: ModelSecuritySummary[];
}
