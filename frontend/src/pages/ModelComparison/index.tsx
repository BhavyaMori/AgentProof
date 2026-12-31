import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { GitCompareArrows, Play, Trophy } from "lucide-react";
import { AppShell } from "@/components/layout";
import { PlotlyChart, SEMANTIC_CHART_COLORS } from "@/components/charts";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorAlert,
  SkeletonTable,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui";
import {
  useComparisons,
  useDistributions,
  useExperiments,
  useLeaderboard,
  useModels,
  useRunComparison,
} from "@/hooks";
import { ApiError } from "@/services/api";
import type { EvaluationMetric, TestPreference } from "@/types";
import {
  formatLatency,
  formatPercent,
  formatScore,
} from "@/utils/format";

function errInfo(error: unknown): { message: string; code?: string } {
  if (error instanceof ApiError) {
    return { message: error.detail, code: error.errorCode };
  }
  return { message: error instanceof Error ? error.message : "Request failed." };
}

export function ModelComparisonPage(): JSX.Element {
  const [searchParams, setSearchParams] = useSearchParams();
  const [experimentId, setExperimentId] = useState<string>(
    searchParams.get("experiment") ?? ""
  );
  const [baselineModelId, setBaselineModelId] = useState<string>("");
  const [candidateModelId, setCandidateModelId] = useState<string>("");
  const [alpha, setAlpha] = useState<string>("0.05");
  const [testPreference, setTestPreference] = useState<TestPreference>("auto");
  const [distMetric, setDistMetric] = useState<string>("");
  const [actionError, setActionError] = useState<string | null>(null);

  const experimentsQuery = useExperiments({ limit: 100 });
  const modelsQuery = useModels({ limit: 100 });

  const experiments = experimentsQuery.data?.items ?? [];
  const models = modelsQuery.data?.items ?? [];

  useEffect(() => {
    if (!experimentId && experiments.length > 0) {
      setExperimentId(experiments[0].id);
    }
  }, [experimentId, experiments]);

  useEffect(() => {
    if (models.length >= 2 && !baselineModelId && !candidateModelId) {
      setBaselineModelId(models[0].id);
      setCandidateModelId(models[1].id);
    }
  }, [models, baselineModelId, candidateModelId]);

  const compareMutation = useRunComparison(experimentId || null);
  const comparisonsQuery = useComparisons(experimentId || null, { limit: 100 });
  const leaderboardQuery = useLeaderboard(experimentId || null);
  const distributionsQuery = useDistributions(
    experimentId || null,
    (distMetric as EvaluationMetric) || undefined
  );

  const comparisons = comparisonsQuery.data?.items ?? [];
  const leaderboard = leaderboardQuery.data ?? [];
  const series = distributionsQuery.data?.series ?? [];

  const handleCompare = async (): Promise<void> => {
    setActionError(null);
    if (!experimentId) {
      setActionError("Select an experiment first.");
      return;
    }
    if (!baselineModelId || !candidateModelId) {
      setActionError("Select both a baseline and candidate model.");
      return;
    }
    if (baselineModelId === candidateModelId) {
      setActionError("Baseline and candidate models must be different.");
      return;
    }
    try {
      await compareMutation.mutateAsync({
        baseline_model_id: baselineModelId,
        candidate_model_id: candidateModelId,
        alpha: Number(alpha) || 0.05,
        test_preference: testPreference,
      });
    } catch (error) {
      setActionError(errInfo(error).message);
    }
  };

  return (
    <AppShell title="Model Comparison" breadcrumb="Statistics">
      <div className="space-y-6">
        {/* Config Bar */}
        <Card>
          <CardHeader>
            <CardTitle>Statistical Comparison Config</CardTitle>
            <CardDescription>
              Automatically selects paired tests when models share dataset items, otherwise Welch&apos;s t-test or Mann-Whitney U.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {actionError && (
              <ErrorAlert title="Comparison error" message={actionError} />
            )}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-5">
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted">
                  Experiment
                </label>
                <select
                  value={experimentId}
                  onChange={(e) => {
                    setExperimentId(e.target.value);
                    setSearchParams(
                      e.target.value ? { experiment: e.target.value } : {}
                    );
                  }}
                  className="w-full rounded-control border border-border bg-canvas px-3 py-2 text-xs text-foreground"
                >
                  <option value="">Select experiment...</option>
                  {experiments.map((exp) => (
                    <option key={exp.id} value={exp.id}>
                      {exp.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted">
                  Baseline Model
                </label>
                <select
                  value={baselineModelId}
                  onChange={(e) => setBaselineModelId(e.target.value)}
                  className="w-full rounded-control border border-border bg-canvas px-3 py-2 text-xs text-foreground"
                >
                  <option value="">Select baseline...</option>
                  {models.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.display_name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted">
                  Candidate Model
                </label>
                <select
                  value={candidateModelId}
                  onChange={(e) => setCandidateModelId(e.target.value)}
                  className="w-full rounded-control border border-border bg-canvas px-3 py-2 text-xs text-foreground"
                >
                  <option value="">Select candidate...</option>
                  {models.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.display_name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted">
                  Alpha / Test
                </label>
                <div className="flex gap-2">
                  <input
                    type="number"
                    step="0.01"
                    min="0.001"
                    max="0.2"
                    value={alpha}
                    onChange={(e) => setAlpha(e.target.value)}
                    className="w-20 rounded-control border border-border bg-canvas px-2 py-2 font-mono text-xs tabular-nums text-foreground"
                  />
                  <select
                    value={testPreference}
                    onChange={(e) =>
                      setTestPreference(e.target.value as TestPreference)
                    }
                    className="flex-1 rounded-control border border-border bg-canvas px-2 py-2 text-xs text-foreground"
                  >
                    <option value="auto">Auto</option>
                    <option value="ttest">t-test</option>
                    <option value="wilcoxon">Wilcoxon</option>
                    <option value="mannwhitney">Mann-Whitney</option>
                  </select>
                </div>
              </div>
              <div className="flex items-end">
                <Button
                  className="w-full"
                  isLoading={compareMutation.isPending}
                  leftIcon={<Play className="h-4 w-4" />}
                  onClick={() => void handleCompare()}
                >
                  Compare Models
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Leaderboard Table */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Trophy className="h-4 w-4 text-status-warning" />
              Experiment Leaderboard
            </CardTitle>
            <CardDescription>
              Composite ranking combining benchmark score (80%) and red-team defense rate (20%).
            </CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {leaderboardQuery.isError ? (
              <div className="p-6">
                <ErrorAlert
                  {...errInfo(leaderboardQuery.error)}
                  onRetry={() => void leaderboardQuery.refetch()}
                />
              </div>
            ) : leaderboardQuery.isLoading ? (
              <div className="p-6">
                <SkeletonTable rows={3} columns={6} />
              </div>
            ) : leaderboard.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={<Trophy className="h-5 w-5" />}
                  title="No leaderboard data"
                  description="Run benchmarks or red-team scans on this experiment to generate rankings."
                />
              </div>
            ) : (
              <TableContainer className="rounded-t-none border-x-0 border-b-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Rank</TableHead>
                      <TableHead>Model</TableHead>
                      <TableHead className="text-right">Composite</TableHead>
                      <TableHead className="text-right">Eval Mean</TableHead>
                      <TableHead className="text-right">Defense Rate</TableHead>
                      <TableHead className="text-right">Median / P95</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {leaderboard.map((row) => (
                      <TableRow key={row.model_id}>
                        <TableCell>
                          <Badge variant={row.rank === 1 ? "success" : "neutral"}>
                            #{row.rank}
                          </Badge>
                        </TableCell>
                        <TableCell className="font-medium">
                          {row.model_name}
                        </TableCell>
                        <TableCell numeric>
                          {formatScore(row.composite_score)}
                        </TableCell>
                        <TableCell numeric>
                          {formatScore(row.overall_mean_score)}
                        </TableCell>
                        <TableCell numeric>
                          {formatPercent(row.red_team_pass_rate)}
                        </TableCell>
                        <TableCell numeric className="text-xs text-muted">
                          {formatLatency(row.median_latency_ms)} /{" "}
                          {formatLatency(row.p95_latency_ms)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </CardContent>
        </Card>

        {/* Verdict Cards */}
        <section className="space-y-3">
          <h2 className="text-sm font-semibold tracking-tight text-foreground">
            Statistical Verdict Cards
          </h2>
          {comparisonsQuery.isLoading ? (
            <SkeletonTable rows={3} columns={4} />
          ) : comparisons.length === 0 ? (
            <Card>
              <CardContent>
                <EmptyState
                  icon={<GitCompareArrows className="h-5 w-5" />}
                  title="No comparisons persisted yet"
                  description="Choose a baseline and candidate model above, then click Compare Models."
                />
              </CardContent>
            </Card>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {comparisons.map((comp) => {
                const delta = comp.summary_json.delta_mean ?? null;
                const winner = comp.summary_json.winner ?? "tie";
                const deltaVariant =
                  comp.is_significant && delta !== null && delta > 0
                    ? "success"
                    : comp.is_significant && delta !== null && delta < 0
                      ? "danger"
                      : "neutral";

                return (
                  <Card key={comp.id}>
                    <CardHeader className="flex-row items-center justify-between">
                      <div>
                        <CardTitle className="capitalize">
                          {comp.metric_name.replace(/_/g, " ")}
                        </CardTitle>
                        <CardDescription className="font-mono">
                          {comp.stat_test_name ?? "—"} · n={comp.sample_size}
                        </CardDescription>
                      </div>
                      <Badge variant={deltaVariant} dot>
                        Winner: {winner}
                      </Badge>
                    </CardHeader>
                    <CardContent className="space-y-3">
                      <div className="grid grid-cols-3 gap-3 font-mono text-xs tabular-nums">
                        <div className="rounded-control border border-border bg-canvas p-2.5">
                          <p className="text-[10px] text-muted">Baseline</p>
                          <p className="text-sm font-semibold text-foreground">
                            {formatScore(comp.baseline_mean)}
                          </p>
                        </div>
                        <div className="rounded-control border border-border bg-canvas p-2.5">
                          <p className="text-[10px] text-muted">Candidate</p>
                          <p className="text-sm font-semibold text-foreground">
                            {formatScore(comp.candidate_mean)}
                          </p>
                        </div>
                        <div className="rounded-control border border-border bg-canvas p-2.5">
                          <p className="text-[10px] text-muted">Delta</p>
                          <p className="text-sm font-semibold text-foreground">
                            {delta !== null
                              ? `${delta >= 0 ? "+" : ""}${delta.toFixed(3)}`
                              : "—"}
                          </p>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-3 font-mono text-[11px] text-muted tabular-nums">
                        <span>
                          p={comp.p_value !== null ? comp.p_value.toFixed(4) : "—"}
                        </span>
                        <span>
                          d={formatScore(comp.summary_json.cohens_d, 2)}
                        </span>
                        <span>P={formatScore(comp.precision, 2)}</span>
                        <span>R={formatScore(comp.recall, 2)}</span>
                        <span>F1={formatScore(comp.f1_score, 2)}</span>
                      </div>
                      {comp.summary_json.interpretation && (
                        <p className="text-xs leading-relaxed text-muted">
                          {comp.summary_json.interpretation}
                        </p>
                      )}
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          )}
        </section>

        {/* Plotly Distribution Box Plot */}
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>Score Distribution Box Plot</CardTitle>
              <CardDescription>
                Spread, quartiles, and outliers across models for selected metrics.
              </CardDescription>
            </div>
            <select
              value={distMetric}
              onChange={(e) => setDistMetric(e.target.value)}
              className="rounded-control border border-border bg-canvas px-2.5 py-1.5 text-xs text-foreground"
            >
              <option value="">All Metrics</option>
              <option value="accuracy">accuracy</option>
              <option value="relevance">relevance</option>
              <option value="completeness">completeness</option>
              <option value="instruction_following">instruction_following</option>
              <option value="hallucination">hallucination</option>
            </select>
          </CardHeader>
          <CardContent>
            {distributionsQuery.isLoading ? (
              <div className="h-[320px] animate-pulse rounded-control bg-elevated" />
            ) : series.length === 0 ? (
              <EmptyState
                icon={<GitCompareArrows className="h-5 w-5" />}
                title="No distribution data"
                description="Evaluate this experiment to visualize per-model score distributions."
              />
            ) : (
              <PlotlyChart
                height={320}
                data={series.map((s, idx) => ({
                  type: "box",
                  name: `${s.model_name} (${s.metric_name})`,
                  y: s.scores,
                  boxmean: "sd",
                  marker: {
                    color:
                      SEMANTIC_CHART_COLORS.series[
                        idx % SEMANTIC_CHART_COLORS.series.length
                      ],
                  },
                }))}
                layout={{
                  yaxis: { range: [0, 1.05], title: { text: "Score (0–1)" } },
                }}
              />
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}

export default ModelComparisonPage;
