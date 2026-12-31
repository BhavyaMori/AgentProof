/**
 * Client-side report export helpers and future server-side /reports endpoint stub.
 * Server-side HTML/PDF generation will be wired in Prompt 10.
 */

import type {
  Experiment,
  ExperimentMetricsSummary,
  LeaderboardEntry,
  RedTeamSummary,
} from "@/types";
import { downloadTextFile } from "@/utils/format";

export interface ClientReportSnapshot {
  generated_at: string;
  experiment: Experiment;
  metrics_summary: ExperimentMetricsSummary | null;
  red_team_summary: RedTeamSummary | null;
  leaderboard: LeaderboardEntry[];
}

export function exportReportJsonSnapshot(snapshot: ClientReportSnapshot): void {
  const filename = `agentproof-${snapshot.experiment.id.slice(0, 8)}-summary.json`;
  downloadTextFile(
    JSON.stringify(snapshot, null, 2),
    filename,
    "application/json;charset=utf-8"
  );
}

export function exportLeaderboardCsvSnapshot(
  experiment: Experiment,
  leaderboard: LeaderboardEntry[]
): void {
  const headers = [
    "rank",
    "model_name",
    "composite_score",
    "overall_mean_score",
    "eval_pass_rate",
    "red_team_pass_rate",
    "median_latency_ms",
    "p95_latency_ms",
    "evaluation_count",
    "run_count",
    "security_finding_count",
  ];
  const escapeCsv = (val: string | number | null | undefined): string => {
    if (val === null || val === undefined) {
      return "";
    }
    const text = String(val);
    if (text.includes(",") || text.includes('"') || text.includes("\n")) {
      return `"${text.replace(/"/g, '""')}"`;
    }
    return text;
  };
  const rows = leaderboard.map((row) =>
    [
      row.rank,
      row.model_name,
      row.composite_score,
      row.overall_mean_score,
      row.eval_pass_rate,
      row.red_team_pass_rate,
      row.median_latency_ms,
      row.p95_latency_ms,
      row.evaluation_count,
      row.run_count,
      row.security_finding_count,
    ]
      .map(escapeCsv)
      .join(",")
  );
  const csv = [headers.join(","), ...rows].join("\n");
  const filename = `agentproof-${experiment.id.slice(0, 8)}-leaderboard.csv`;
  downloadTextFile(csv, filename, "text/csv;charset=utf-8");
}

export const SERVER_EXPORT_FORMATS = ["html", "pdf"] as const;
