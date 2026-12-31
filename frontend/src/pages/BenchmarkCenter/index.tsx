import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Gauge, Play } from "lucide-react";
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
  Modal,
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
  useEvaluateExperiment,
  useEvaluations,
  useEvaluators,
  useExperiments,
  useMetricsSummary,
  useModels,
} from "@/hooks";
import { ApiError } from "@/services/api";
import type { EvaluationMetric, EvaluationResult } from "@/types";
import { formatScore, statusBadgeVariant, truncateHash } from "@/utils/format";

const METRIC_OPTIONS: readonly EvaluationMetric[] = [
  "accuracy",
  "relevance",
  "completeness",
  "instruction_following",
  "hallucination",
  "consistency",
  "tool_use",
  "safety",
];

function errInfo(error: unknown): { message: string; code?: string } {
  if (error instanceof ApiError) {
    return { message: error.detail, code: error.errorCode };
  }
  return { message: error instanceof Error ? error.message : "Request failed." };
}

export function BenchmarkCenterPage(): JSX.Element {
  const [searchParams, setSearchParams] = useSearchParams();
  const [experimentId, setExperimentId] = useState<string>(
    searchParams.get("experiment") ?? ""
  );
  const [selectedEvaluators, setSelectedEvaluators] = useState<string[]>([
    "accuracy",
    "relevance",
    "hallucination_detector",
  ]);
  const [judgeModelId, setJudgeModelId] = useState<string>("");
  const [threshold, setThreshold] = useState<number>(0.7);
  const [metricFilter, setMetricFilter] = useState<string>("");
  const [passedFilter, setPassedFilter] = useState<string>("");
  const [modelFilter, setModelFilter] = useState<string>("");
  const [selectedRow, setSelectedRow] = useState<EvaluationResult | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const experimentsQuery = useExperiments({ limit: 100 });
  const evaluatorsQuery = useEvaluators();
  const modelsQuery = useModels({ limit: 100 });

  const experiments = experimentsQuery.data?.items ?? [];
  useEffect(() => {
    if (!experimentId && experiments.length > 0) {
      setExperimentId(experiments[0].id);
    }
  }, [experimentId, experiments]);

  const activeExperiment = experiments.find((e) => e.id === experimentId) ?? null;
  const shouldPoll =
    activeExperiment?.status === "pending" ||
    activeExperiment?.status === "running";

  const evaluateMutation = useEvaluateExperiment(experimentId || null);
  const summaryQuery = useMetricsSummary(experimentId || null, shouldPoll);
  const evalsQuery = useEvaluations(
    experimentId || null,
    {
      limit: 100,
      model_id: modelFilter || undefined,
      metric_name: (metricFilter as EvaluationMetric) || undefined,
      passed:
        passedFilter === ""
          ? undefined
          : passedFilter === "true",
    },
    shouldPoll
  );

  const evaluators = evaluatorsQuery.data ?? [];
  const models = modelsQuery.data?.items ?? [];
  const summaryModels = summaryQuery.data?.models ?? [];

  const passRateByMetric = useMemo(() => {
    const agg = new Map<string, { sum: number; count: number }>();
    for (const model of summaryModels) {
      for (const m of model.metrics) {
        const entry = agg.get(m.metric_name) ?? { sum: 0, count: 0 };
        entry.sum += m.pass_rate * m.count;
        entry.count += m.count;
        agg.set(m.metric_name, entry);
      }
    }
    return Array.from(agg.entries()).map(([metric, v]) => ({
      metric,
      rate: v.count > 0 ? v.sum / v.count : 0,
    }));
  }, [summaryModels]);

  const toggleEvaluator = (name: string): void => {
    setSelectedEvaluators((prev) =>
      prev.includes(name) ? prev.filter((item) => item !== name) : [...prev, name]
    );
  };

  const handleRunEvaluation = async (): Promise<void> => {
    setActionError(null);
    if (!experimentId) {
      setActionError("Select an experiment first.");
      return;
    }
    if (selectedEvaluators.length === 0) {
      setActionError("Select at least one evaluator.");
      return;
    }
    try {
      await evaluateMutation.mutateAsync({
        evaluator_names: selectedEvaluators,
        judge_model_id: judgeModelId || null,
        threshold,
      });
    } catch (error) {
      setActionError(errInfo(error).message);
    }
  };

  const unsupportedClaims = Array.isArray(
    selectedRow?.evidence_json?.unsupported_claims
  )
    ? (selectedRow.evidence_json.unsupported_claims as unknown[]).map(String)
    : [];
  const unverifiedNumbers = Array.isArray(
    selectedRow?.evidence_json?.unverified_numbers
  )
    ? (selectedRow.evidence_json.unverified_numbers as unknown[]).map(String)
    : [];

  return (
    <AppShell
      title="Benchmark Center"
      breadcrumb="Benchmarks"
      statusBadge={
        activeExperiment
          ? {
              label: activeExperiment.status,
              variant: statusBadgeVariant(activeExperiment.status),
            }
          : undefined
      }
    >
      <div className="space-y-6">
        {/* Experiment selector */}
        <Card>
          <CardContent className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-1 flex-wrap items-center gap-3">
              <label className="text-xs font-medium text-muted">Experiment</label>
              <select
                value={experimentId}
                onChange={(e) => {
                  setExperimentId(e.target.value);
                  setSearchParams(
                    e.target.value ? { experiment: e.target.value } : {}
                  );
                }}
                className="min-w-[260px] rounded-control border border-border bg-canvas px-3 py-2 text-sm text-foreground"
              >
                <option value="">Select an experiment...</option>
                {experiments.map((exp) => (
                  <option key={exp.id} value={exp.id}>
                    {exp.name} ({exp.status})
                  </option>
                ))}
              </select>
              {activeExperiment?.dataset_hash && (
                <Badge variant="neutral" className="font-mono">
                  SHA {truncateHash(activeExperiment.dataset_hash, 10)}
                </Badge>
              )}
            </div>
            <span className="font-mono text-xs text-muted">
              Direction: 0.0 → 1.0 (higher is better)
            </span>
          </CardContent>
        </Card>

        {/* Evaluators & Adapter Status Strip */}
        <Card>
          <CardHeader>
            <CardTitle>Evaluators &amp; External Harnesses</CardTitle>
            <CardDescription>
              Built-in deterministic evaluators run locally; optional adapters degrade gracefully when not installed.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {evaluatorsQuery.isError && (
              <ErrorAlert
                {...errInfo(evaluatorsQuery.error)}
                onRetry={() => void evaluatorsQuery.refetch()}
              />
            )}
            <div className="flex flex-wrap gap-2">
              {evaluators.map((ev) => (
                <button
                  key={ev.name}
                  type="button"
                  disabled={!ev.available}
                  onClick={() => toggleEvaluator(ev.name)}
                  title={ev.reason ?? ev.description}
                  className={`inline-flex items-center gap-2 rounded-control border px-3 py-1.5 text-xs transition-colors ${
                    !ev.available
                      ? "cursor-not-allowed border-border bg-canvas/50 text-muted opacity-70"
                      : selectedEvaluators.includes(ev.name)
                        ? "border-accent bg-accent/15 text-foreground"
                        : "border-border bg-canvas text-muted hover:text-foreground"
                  }`}
                >
                  <span className="font-mono">{ev.name}</span>
                  <Badge variant={ev.available ? "success" : "warning"}>
                    {ev.available ? "Available" : "Optional"}
                  </Badge>
                </button>
              ))}
            </div>

            {actionError && (
              <ErrorAlert title="Evaluation error" message={actionError} />
            )}

            <div className="flex flex-wrap items-end gap-4 border-t border-border pt-4">
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted">
                  Judge Model (for LLM-as-a-Judge)
                </label>
                <select
                  value={judgeModelId}
                  onChange={(e) => setJudgeModelId(e.target.value)}
                  className="rounded-control border border-border bg-canvas px-3 py-2 text-xs text-foreground"
                >
                  <option value="">None (deterministic only)</option>
                  {models.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.display_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-xs font-medium text-muted">
                  Pass Threshold:{" "}
                  <span className="font-mono tabular-nums text-foreground">
                    {threshold.toFixed(2)}
                  </span>
                </label>
                <input
                  type="range"
                  min={0.5}
                  max={0.95}
                  step={0.05}
                  value={threshold}
                  onChange={(e) => setThreshold(Number(e.target.value))}
                  className="block w-44 accent-accent"
                />
              </div>

              <Button
                className="ml-auto"
                isLoading={evaluateMutation.isPending}
                leftIcon={<Play className="h-4 w-4" />}
                onClick={() => void handleRunEvaluation()}
              >
                Run Evaluation
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* 2-Column Plotly Grid */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Per-Model Metric Comparison</CardTitle>
              <CardDescription>
                Mean scores normalized to [0.0, 1.0] (higher is better).
              </CardDescription>
            </CardHeader>
            <CardContent>
              {summaryQuery.isLoading ? (
                <div className="h-[280px] animate-pulse rounded-control bg-elevated" />
              ) : summaryModels.length === 0 ? (
                <EmptyState
                  icon={<Gauge className="h-5 w-5" />}
                  title="No benchmark metrics yet"
                  description="Run evaluation on this experiment to compare model scores across metrics."
                />
              ) : (
                <PlotlyChart
                  height={280}
                  data={summaryModels.map((model, idx) => ({
                    type: "bar",
                    name: model.model_name,
                    x: model.metrics.map((m) => m.metric_name),
                    y: model.metrics.map((m) => m.mean_score),
                    marker: {
                      color:
                        SEMANTIC_CHART_COLORS.series[
                          idx % SEMANTIC_CHART_COLORS.series.length
                        ],
                    },
                  }))}
                  layout={{
                    barmode: "group",
                    yaxis: { range: [0, 1.05], title: { text: "Mean Score" } },
                  }}
                />
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Pass Rate by Metric</CardTitle>
              <CardDescription>
                Fraction of evaluated responses meeting the pass threshold.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {summaryQuery.isLoading ? (
                <div className="h-[280px] animate-pulse rounded-control bg-elevated" />
              ) : passRateByMetric.length === 0 ? (
                <EmptyState
                  icon={<Gauge className="h-5 w-5" />}
                  title="No pass-rate data"
                  description="Evaluate an experiment to view pass rates by metric."
                />
              ) : (
                <PlotlyChart
                  height={280}
                  data={[
                    {
                      type: "bar",
                      x: passRateByMetric.map((item) => item.metric),
                      y: passRateByMetric.map((item) => item.rate * 100),
                      marker: { color: SEMANTIC_CHART_COLORS.success },
                      hovertemplate: "%{x}: <b>%{y:.1f}%</b><extra></extra>",
                    },
                  ]}
                  layout={{
                    yaxis: { range: [0, 105], title: { text: "Pass Rate (%)" } },
                  }}
                />
              )}
            </CardContent>
          </Card>
        </section>

        {/* Results Table */}
        <Card>
          <CardHeader className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Evaluation Results</CardTitle>
              <CardDescription>
                Click any row to inspect judge rationale and hallucination evidence.
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-2">
              <select
                value={modelFilter}
                onChange={(e) => setModelFilter(e.target.value)}
                className="rounded-control border border-border bg-canvas px-2.5 py-1.5 text-xs text-foreground"
              >
                <option value="">All Models</option>
                {models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.display_name}
                  </option>
                ))}
              </select>
              <select
                value={metricFilter}
                onChange={(e) => setMetricFilter(e.target.value)}
                className="rounded-control border border-border bg-canvas px-2.5 py-1.5 text-xs text-foreground"
              >
                <option value="">All Metrics</option>
                {METRIC_OPTIONS.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
              <select
                value={passedFilter}
                onChange={(e) => setPassedFilter(e.target.value)}
                className="rounded-control border border-border bg-canvas px-2.5 py-1.5 text-xs text-foreground"
              >
                <option value="">All Outcomes</option>
                <option value="true">Passed</option>
                <option value="false">Failed</option>
              </select>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            {evalsQuery.isError ? (
              <div className="p-6">
                <ErrorAlert
                  {...errInfo(evalsQuery.error)}
                  onRetry={() => void evalsQuery.refetch()}
                />
              </div>
            ) : evalsQuery.isLoading ? (
              <div className="p-6">
                <SkeletonTable rows={5} columns={5} />
              </div>
            ) : (evalsQuery.data?.items ?? []).length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={<Gauge className="h-5 w-5" />}
                  title="No evaluation rows found"
                  description="Run an evaluation job or clear your filters."
                />
              </div>
            ) : (
              <TableContainer className="rounded-t-none border-x-0 border-b-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Evaluator</TableHead>
                      <TableHead>Metric</TableHead>
                      <TableHead>Adapter</TableHead>
                      <TableHead className="text-right">Score</TableHead>
                      <TableHead>Outcome</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(evalsQuery.data?.items ?? []).map((row) => (
                      <TableRow
                        key={row.id}
                        className="cursor-pointer"
                        onClick={() => setSelectedRow(row)}
                      >
                        <TableCell className="font-mono text-xs">
                          {row.evaluator_name}
                        </TableCell>
                        <TableCell>
                          <Badge variant="info">{row.metric_name}</Badge>
                        </TableCell>
                        <TableCell className="font-mono text-xs text-muted">
                          {row.tool_adapter}
                        </TableCell>
                        <TableCell numeric>{formatScore(row.score)}</TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              row.passed === true
                                ? "success"
                                : row.passed === false
                                  ? "danger"
                                  : "neutral"
                            }
                            dot
                          >
                            {row.passed === true
                              ? "Pass"
                              : row.passed === false
                                ? "Fail"
                                : "N/A"}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Evaluation Detail Modal */}
      <Modal
        open={Boolean(selectedRow)}
        onClose={() => setSelectedRow(null)}
        title={`Evaluation Detail — ${selectedRow?.metric_name ?? ""}`}
        description={`Evaluator: ${selectedRow?.evaluator_name ?? ""} · Score: ${formatScore(selectedRow?.score)}`}
      >
        {selectedRow && (
          <div className="space-y-4">
            <div className="space-y-1">
              <span className="text-xs font-medium text-muted">Rationale</span>
              <p className="rounded-control border border-border bg-canvas p-3 text-xs text-foreground">
                {selectedRow.rationale ?? "No rationale recorded."}
              </p>
            </div>

            {unsupportedClaims.length > 0 && (
              <div className="space-y-1.5">
                <span className="text-xs font-medium text-status-danger">
                  Unsupported Claims
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {unsupportedClaims.map((claim, idx) => (
                    <Badge key={idx} variant="danger">
                      {claim}
                    </Badge>
                  ))}
                </div>
              </div>
            )}

            {unverifiedNumbers.length > 0 && (
              <div className="space-y-1.5">
                <span className="text-xs font-medium text-status-danger">
                  Unverified Numbers
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {unverifiedNumbers.map((num, idx) => (
                    <Badge key={idx} variant="danger" className="font-mono">
                      {num}
                    </Badge>
                  ))}
                </div>
              </div>
            )}

            <div className="space-y-1">
              <span className="text-xs font-medium text-muted">
                Evidence JSON
              </span>
              <pre className="max-h-48 overflow-y-auto rounded-control border border-border bg-canvas p-3 font-mono text-[11px] text-muted">
                {JSON.stringify(selectedRow.evidence_json, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </Modal>
    </AppShell>
  );
}

export default BenchmarkCenterPage;
