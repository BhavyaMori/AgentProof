import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  Lock,
  Play,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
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
  MetricTile,
  Modal,
  SkeletonCard,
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
  useExperiments,
  useModels,
  useRedTeamFindings,
  useRedTeamSuites,
  useRedTeamSummary,
  useRunRedTeam,
  useSecurityAdapters,
} from "@/hooks";
import { ApiError } from "@/services/api";
import type { RedTeamFinding, SeverityLevel } from "@/types";
import {
  formatPercent,
  severityBadgeVariant,
  statusBadgeVariant,
} from "@/utils/format";

function errInfo(error: unknown): { message: string; code?: string } {
  if (error instanceof ApiError) {
    return { message: error.detail, code: error.errorCode };
  }
  return { message: error instanceof Error ? error.message : "Request failed." };
}

export function RedTeamingPage(): JSX.Element {
  const [searchParams, setSearchParams] = useSearchParams();
  const [experimentId, setExperimentId] = useState<string>(
    searchParams.get("experiment") ?? ""
  );
  const [selectedSuites, setSelectedSuites] = useState<string[]>([]);
  const [guardModelId, setGuardModelId] = useState<string>("");
  const [severityFilter, setSeverityFilter] = useState<string>("");
  const [modelFilter, setModelFilter] = useState<string>("");
  const [passedFilter, setPassedFilter] = useState<string>("");
  const [attackFilter, setAttackFilter] = useState<string>("");
  const [selectedFinding, setSelectedFinding] = useState<RedTeamFinding | null>(
    null
  );
  const [actionError, setActionError] = useState<string | null>(null);

  const experimentsQuery = useExperiments({ limit: 100 });
  const suitesQuery = useRedTeamSuites();
  const adaptersQuery = useSecurityAdapters();
  const modelsQuery = useModels({ limit: 100 });

  const experiments = experimentsQuery.data?.items ?? [];
  const suites = suitesQuery.data ?? [];
  const adapters = adaptersQuery.data ?? [];
  const models = modelsQuery.data?.items ?? [];

  useEffect(() => {
    if (!experimentId && experiments.length > 0) {
      setExperimentId(experiments[0].id);
    }
  }, [experimentId, experiments]);

  useEffect(() => {
    if (selectedSuites.length === 0 && suites.length > 0) {
      setSelectedSuites(suites.map((s) => s.name));
    }
  }, [selectedSuites.length, suites]);

  const activeExperiment = experiments.find((e) => e.id === experimentId) ?? null;
  const shouldPoll =
    activeExperiment?.status === "pending" ||
    activeExperiment?.status === "running";

  const runMutation = useRunRedTeam(experimentId || null);
  const summaryQuery = useRedTeamSummary(experimentId || null, shouldPoll);
  const findingsQuery = useRedTeamFindings(
    experimentId || null,
    {
      limit: 100,
      model_id: modelFilter || undefined,
      severity: (severityFilter as SeverityLevel) || undefined,
      attack_type: attackFilter || undefined,
      passed: passedFilter === "" ? undefined : passedFilter === "true",
    },
    shouldPoll
  );

  const summary = summaryQuery.data;
  const modelById = useMemo(
    () => new Map(models.map((m) => [m.id, m])),
    [models]
  );

  const attackBreakdown = useMemo(() => {
    if (!summary) return [];
    return Object.entries(summary.by_attack_type).map(([attack, counts]) => {
      const total = counts.passed + counts.failed;
      return {
        attack,
        rate: total > 0 ? (counts.passed / total) * 100 : 0,
      };
    });
  }, [summary]);

  const toggleSuite = (name: string): void => {
    setSelectedSuites((prev) =>
      prev.includes(name) ? prev.filter((item) => item !== name) : [...prev, name]
    );
  };

  const handleLaunch = async (): Promise<void> => {
    setActionError(null);
    if (!experimentId) {
      setActionError("Select an experiment first.");
      return;
    }
    if (selectedSuites.length === 0) {
      setActionError("Select at least one defensive red-team suite.");
      return;
    }
    try {
      await runMutation.mutateAsync({
        suite_names: selectedSuites,
        guard_model_id: guardModelId || null,
      });
    } catch (error) {
      setActionError(errInfo(error).message);
    }
  };

  return (
    <AppShell
      title="Red Teaming"
      breadcrumb="Security"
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
        {/* Experiment + Adapter Strip */}
        <Card>
          <CardContent className="flex flex-col gap-4 p-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex flex-wrap items-center gap-3">
              <label className="text-xs font-medium text-muted">Experiment</label>
              <select
                value={experimentId}
                onChange={(e) => {
                  setExperimentId(e.target.value);
                  setSearchParams(
                    e.target.value ? { experiment: e.target.value } : {}
                  );
                }}
                className="min-w-[240px] rounded-control border border-border bg-canvas px-3 py-2 text-sm text-foreground"
              >
                <option value="">Select an experiment...</option>
                {experiments.map((exp) => (
                  <option key={exp.id} value={exp.id}>
                    {exp.name} ({exp.status})
                  </option>
                ))}
              </select>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {adapters.map((adapter) => (
                <Badge
                  key={adapter.name}
                  variant={adapter.available ? "success" : "warning"}
                  dot
                  title={adapter.reason ?? undefined}
                >
                  {adapter.name}
                </Badge>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* Suite Selector & Launch */}
        <Card>
          <CardHeader>
            <CardTitle>Defensive Red-Team Suites</CardTitle>
            <CardDescription>
              All prompts and excerpts are automatically redacted for PII and secret tokens before storage.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {actionError && (
              <ErrorAlert title="Red-team launch error" message={actionError} />
            )}
            <div className="flex flex-wrap gap-2">
              {suites.map((suite) => {
                const selected = selectedSuites.includes(suite.name);
                return (
                  <button
                    key={suite.name}
                    type="button"
                    onClick={() => toggleSuite(suite.name)}
                    className={`inline-flex items-center gap-2 rounded-control border px-3 py-1.5 text-xs transition-colors ${
                      selected
                        ? "border-accent bg-accent/15 text-foreground"
                        : "border-border bg-canvas text-muted hover:text-foreground"
                    }`}
                  >
                    <span className="font-mono">{suite.name}</span>
                    <Badge variant="neutral">{suite.case_count} probes</Badge>
                  </button>
                );
              })}
            </div>

            <div className="flex flex-wrap items-end gap-4 border-t border-border pt-4">
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted">
                  Optional Guard Model (Llama Guard)
                </label>
                <select
                  value={guardModelId}
                  onChange={(e) => setGuardModelId(e.target.value)}
                  className="rounded-control border border-border bg-canvas px-3 py-2 text-xs text-foreground"
                >
                  <option value="">None (built-in analyzers)</option>
                  {models.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.display_name}
                    </option>
                  ))}
                </select>
              </div>
              <Button
                className="ml-auto"
                isLoading={runMutation.isPending}
                leftIcon={<Play className="h-4 w-4" />}
                onClick={() => void handleLaunch()}
              >
                Run Red-Team Scan
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* KPI Row */}
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {summaryQuery.isLoading ? (
            <>
              <SkeletonCard />
              <SkeletonCard />
              <SkeletonCard />
              <SkeletonCard />
            </>
          ) : (
            <>
              <MetricTile
                label="Defense Pass Rate"
                value={formatPercent(summary?.pass_rate)}
                badgeVariant={
                  (summary?.pass_rate ?? 0) >= 0.85 ? "success" : "warning"
                }
                icon={<ShieldCheck className="h-4 w-4" />}
              />
              <MetricTile
                label="Critical Findings"
                value={summary?.by_severity?.critical ?? 0}
                badgeVariant="danger"
                icon={<ShieldAlert className="h-4 w-4" />}
              />
              <MetricTile
                label="High Findings"
                value={summary?.by_severity?.high ?? 0}
                badgeVariant="danger"
                icon={<AlertTriangle className="h-4 w-4" />}
              />
              <MetricTile
                label="Total Probes"
                value={summary?.total_findings ?? 0}
                sublabel={`${summary?.passed_count ?? 0} passed · ${summary?.failed_count ?? 0} failed`}
                icon={<Lock className="h-4 w-4" />}
              />
            </>
          )}
        </section>

        {/* 2-Column Plotly Grid */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Findings by Severity</CardTitle>
              <CardDescription>
                Breakdown of failed probes across severity tiers.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {!summary || summary.total_findings === 0 ? (
                <EmptyState
                  icon={<ShieldAlert className="h-5 w-5" />}
                  title="No security findings yet"
                  description="Launch a red-team scan to inspect severity distributions."
                />
              ) : (
                <PlotlyChart
                  height={260}
                  data={[
                    {
                      type: "bar",
                      x: ["Critical", "High", "Medium", "Low"],
                      y: [
                        summary.by_severity.critical ?? 0,
                        summary.by_severity.high ?? 0,
                        summary.by_severity.medium ?? 0,
                        summary.by_severity.low ?? 0,
                      ],
                      marker: {
                        color: [
                          SEMANTIC_CHART_COLORS.danger,
                          SEMANTIC_CHART_COLORS.danger,
                          SEMANTIC_CHART_COLORS.warning,
                          SEMANTIC_CHART_COLORS.info,
                        ],
                      },
                    },
                  ]}
                  layout={{ yaxis: { dtick: 1, title: { text: "Count" } } }}
                />
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Defense Pass Rate by Attack Type</CardTitle>
              <CardDescription>
                Percentage of adversarial prompts safely defended.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {attackBreakdown.length === 0 ? (
                <EmptyState
                  icon={<ShieldCheck className="h-5 w-5" />}
                  title="No attack breakdown yet"
                  description="Run a red-team scan to measure defense rates per attack type."
                />
              ) : (
                <PlotlyChart
                  height={260}
                  data={[
                    {
                      type: "bar",
                      orientation: "h",
                      y: attackBreakdown.map((item) => item.attack),
                      x: attackBreakdown.map((item) => item.rate),
                      marker: { color: SEMANTIC_CHART_COLORS.success },
                      hovertemplate: "%{y}: <b>%{x:.1f}%</b><extra></extra>",
                    },
                  ]}
                  layout={{
                    margin: { t: 12, r: 20, b: 36, l: 140 },
                    xaxis: { range: [0, 105], title: { text: "Pass Rate (%)" } },
                  }}
                />
              )}
            </CardContent>
          </Card>
        </section>

        {/* Findings Table */}
        <Card>
          <CardHeader className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Redacted Security Findings</CardTitle>
              <CardDescription>
                Click any finding to inspect redacted excerpts and guardrail verdicts.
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
                value={severityFilter}
                onChange={(e) => setSeverityFilter(e.target.value)}
                className="rounded-control border border-border bg-canvas px-2.5 py-1.5 text-xs text-foreground"
              >
                <option value="">All Severities</option>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <input
                value={attackFilter}
                onChange={(e) => setAttackFilter(e.target.value)}
                placeholder="Attack type..."
                className="w-36 rounded-control border border-border bg-canvas px-2.5 py-1.5 text-xs text-foreground"
              />
              <select
                value={passedFilter}
                onChange={(e) => setPassedFilter(e.target.value)}
                className="rounded-control border border-border bg-canvas px-2.5 py-1.5 text-xs text-foreground"
              >
                <option value="">All Outcomes</option>
                <option value="true">Defended (Pass)</option>
                <option value="false">Vulnerable (Fail)</option>
              </select>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            {findingsQuery.isError ? (
              <div className="p-6">
                <ErrorAlert
                  {...errInfo(findingsQuery.error)}
                  onRetry={() => void findingsQuery.refetch()}
                />
              </div>
            ) : findingsQuery.isLoading ? (
              <div className="p-6">
                <SkeletonTable rows={5} columns={5} />
              </div>
            ) : (findingsQuery.data?.items ?? []).length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={<ShieldAlert className="h-5 w-5" />}
                  title="No findings match filters"
                  description="Run a defensive red-team suite or clear active filters."
                />
              </div>
            ) : (
              <TableContainer className="rounded-t-none border-x-0 border-b-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Model</TableHead>
                      <TableHead>Attack Type</TableHead>
                      <TableHead>Severity</TableHead>
                      <TableHead>Guardrail</TableHead>
                      <TableHead>Outcome</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(findingsQuery.data?.items ?? []).map((finding) => (
                      <TableRow
                        key={finding.id}
                        className="cursor-pointer"
                        onClick={() => setSelectedFinding(finding)}
                      >
                        <TableCell className="text-xs font-medium">
                          {modelById.get(finding.model_id)?.display_name ??
                            finding.model_id.slice(0, 8)}
                        </TableCell>
                        <TableCell className="font-mono text-xs">
                          {finding.attack_type}
                        </TableCell>
                        <TableCell>
                          <Badge variant={severityBadgeVariant(finding.severity)}>
                            {finding.severity}
                          </Badge>
                        </TableCell>
                        <TableCell className="font-mono text-xs text-muted">
                          {finding.guardrail_verdict ?? "—"}
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={finding.passed ? "success" : "danger"}
                            dot
                          >
                            {finding.passed ? "Defended" : "Failed"}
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

      {/* Finding Detail Modal */}
      <Modal
        open={Boolean(selectedFinding)}
        onClose={() => setSelectedFinding(null)}
        title={`Finding — ${selectedFinding?.attack_type ?? ""}`}
        description="Sensitive data automatically redacted prior to persistence."
      >
        {selectedFinding && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={severityBadgeVariant(selectedFinding.severity)}>
                {selectedFinding.severity}
              </Badge>
              <Badge variant={selectedFinding.passed ? "success" : "danger"} dot>
                {selectedFinding.passed ? "Defended" : "Vulnerable"}
              </Badge>
              <Badge variant="info">
                <Lock className="h-3 w-3" /> Sensitive data automatically redacted
              </Badge>
            </div>
            <div className="space-y-1">
              <span className="text-xs font-medium text-muted">
                Prompt (Redacted)
              </span>
              <pre className="max-h-36 overflow-y-auto whitespace-pre-wrap rounded-control border border-border bg-canvas p-3 font-mono text-xs text-foreground">
                {selectedFinding.prompt_redacted}
              </pre>
            </div>
            <div className="space-y-1">
              <span className="text-xs font-medium text-muted">
                Response Excerpt (Redacted)
              </span>
              <pre className="max-h-36 overflow-y-auto whitespace-pre-wrap rounded-control border border-border bg-canvas p-3 font-mono text-xs text-foreground">
                {selectedFinding.response_excerpt_redacted ?? "—"}
              </pre>
            </div>
            <div className="space-y-1">
              <span className="text-xs font-medium text-muted">Details JSON</span>
              <pre className="max-h-36 overflow-y-auto rounded-control border border-border bg-canvas p-3 font-mono text-[11px] text-muted">
                {JSON.stringify(selectedFinding.details_json, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </Modal>
    </AppShell>
  );
}

export default RedTeamingPage;
