import type { UUID } from "./common";

export type ReportFormat = "html" | "pdf" | "json" | "csv";

export interface ReportGenerateRequest {
  title: string;
  format: ReportFormat;
}

export interface ReportSummaryJson {
  experiment_name?: string;
  file_size_bytes?: number;
  overall_mean_score?: number | null;
  total_evaluations?: number;
  red_team_pass_rate?: number | null;
  total_findings?: number;
  failed_findings?: number;
  comparison_count?: number;
  [key: string]: unknown;
}

export interface Report {
  id: UUID;
  experiment_id: UUID;
  title: string;
  format: ReportFormat;
  summary_json: ReportSummaryJson;
  generated_at: string;
  created_at: string;
  updated_at: string;
}

export interface ReportFormatAvailability {
  format: ReportFormat;
  available: boolean;
  reason: string | null;
  media_type: string;
}
