import { useMemo } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Database,
  FlaskConical,
  Gauge,
  LayoutDashboard,
  Server,
  ShieldAlert,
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
import { useDatasets, useExperiments, useModels } from "@/hooks";
import { ApiError } from "@/services/api";
import {
  formatDateTime,
  statusBadgeVariant,
  truncateHash,
} from "@/utils/format";

function getErrorInfo(error: unknown): { message: string; code?: string } {
  if (error instanceof ApiError) {
    return { message: error.detail, code: error.errorCode };
  }
  return {
    message: error instanceof Error ? error.message : "Unexpected request error.",
  };
}

export function EvaluationCenterPage(): JSX.Element {
  const modelsQuery = useModels({ limit: 100 });
  const datasetsQuery = useDatasets({ limit: 100 });
  const experimentsQuery = useExperiments({ limit: 50 });

  const experiments = experimentsQuery.data?.items ?? [];
  const totalModels = modelsQuery.data?.total ?? 0;
  const totalDatasets = datasetsQuery.data?.total ?? 0;
  const totalExperiments = experimentsQuery.data?.total ?? 0;

  const statusCounts = useMemo(() => {
    const counts = {
      pending: 0,
      running: 0,
      completed: 0,
      failed: 0,
      cancelled: 0,
    };
    for (const exp of experiments) {
      counts[exp.status] += 1;
    }
    return counts;
  }, [experiments]);

  const activeCount = statusCounts.pending + statusCounts.running;
  const hasAnyError =
    modelsQuery.isError || datasetsQuery.isError || experimentsQuery.isError;
  const firstError =
    modelsQuery.error ?? datasetsQuery.error ?? experimentsQuery.error;
  const errorInfo = hasAnyError ? getErrorInfo(firstError) : null;

  const retryAll = (): void => {
    void modelsQuery.refetch();
    void datasetsQuery.refetch();
    void experimentsQuery.refetch();
  };

  return (
    <AppShell
      title="AI Evaluation Center"
      breadcrumb="Overview"
      statusBadge={
        activeCount > 0
          ? { label: `${activeCount} Active`, variant: "accent" }
          : { label: "Idle", variant: "neutral" }
      }
    >
      <div className="space-y-6">
        {errorInfo && (
          <ErrorAlert
            message={errorInfo.message}
            errorCode={errorInfo.code}
            onRetry={retryAll}
          />
        )}

        {/* Top KPI Row */}
        <section
          aria-label="Key Platform Metrics"
          className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
        >
          {modelsQuery.isLoading ? (
            <SkeletonCard />
          ) : (
            <MetricTile
              label="Registered Models"
              value={totalModels}
              sublabel="Active endpoints & checkpoints"
              icon={<Server className="h-4 w-4" />}
            />
          )}

          {datasetsQuery.isLoading ? (
            <SkeletonCard />
          ) : (
            <MetricTile
              label="Datasets"
              value={totalDatasets}
              sublabel="SHA-256 verified sets"
              icon={<Database className="h-4 w-4" />}
            />
          )}

          {experimentsQuery.isLoading ? (
            <SkeletonCard />
          ) : (
            <MetricTile
              label="Total Experiments"
              value={totalExperiments}
              sublabel="Testing, benchmark & red-team"
              icon={<LayoutDashboard className="h-4 w-4" />}
            />
          )}

          {experimentsQuery.isLoading ? (
            <SkeletonCard />
          ) : (
            <MetricTile
              label="Running / Completed"
              value={`${activeCount} / ${statusCounts.completed}`}
              sublabel={
                activeCount > 0 ? "Polling live every 3s" : "No active jobs"
              }
              delta={activeCount > 0 ? "LIVE" : undefined}
              badgeVariant={activeCount > 0 ? "accent" : "success"}
              icon={<Activity className="h-4 w-4" />}
            />
          )}
        </section>

        {/* Two-Column Overview */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>Experiments by Status</CardTitle>
              <CardDescription>
                Distribution of recent evaluation, testing, and security runs.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {experimentsQuery.isLoading ? (
                <div className="h-[260px] animate-pulse rounded-control bg-elevated" />
              ) : experiments.length === 0 ? (
                <EmptyState
                  icon={<Activity className="h-5 w-5" />}
                  title="No experiments yet"
                  description="Launch your first model test or red-team suite to track run statuses and reliability metrics."
                />
              ) : (
                <PlotlyChart
                  height={260}
                  data={[
                    {
                      type: "bar",
                      orientation: "h",
                      y: ["Cancelled", "Failed", "Completed", "Running", "Pending"],
                      x: [
                        statusCounts.cancelled,
                        statusCounts.failed,
                        statusCounts.completed,
                        statusCounts.running,
                        statusCounts.pending,
                      ],
                      marker: {
                        color: [
                          SEMANTIC_CHART_COLORS.info,
                          SEMANTIC_CHART_COLORS.danger,
                          SEMANTIC_CHART_COLORS.success,
                          SEMANTIC_CHART_COLORS.primary,
                          SEMANTIC_CHART_COLORS.secondary,
                        ],
                      },
                      hovertemplate: "%{y}: <b>%{x}</b><extra></extra>",
                    },
                  ]}
                  layout={{
                    margin: { t: 12, r: 24, b: 36, l: 84 },
                    xaxis: { dtick: 1, title: { text: "Experiments" } },
                  }}
                />
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Quick Actions</CardTitle>
              <CardDescription>
                Jump directly into core evaluation workflows.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <Link to="/testing" className="block">
                <Button
                  variant="secondary"
                  className="w-full justify-between"
                  leftIcon={<FlaskConical className="h-4 w-4 text-accent" />}
                  rightIcon={<ArrowRight className="h-4 w-4 text-muted" />}
                >
                  Register Model &amp; Test
                </Button>
              </Link>
              <Link to="/datasets" className="block">
                <Button
                  variant="secondary"
                  className="w-full justify-between"
                  leftIcon={<Database className="h-4 w-4 text-status-cyan" />}
                  rightIcon={<ArrowRight className="h-4 w-4 text-muted" />}
                >
                  Upload Dataset
                </Button>
              </Link>
              <Link to="/benchmarks" className="block">
                <Button
                  variant="secondary"
                  className="w-full justify-between"
                  leftIcon={<Gauge className="h-4 w-4 text-status-success" />}
                  rightIcon={<ArrowRight className="h-4 w-4 text-muted" />}
                >
                  Run Benchmark Suite
                </Button>
              </Link>
              <Link to="/red-teaming" className="block">
                <Button
                  variant="secondary"
                  className="w-full justify-between"
                  leftIcon={
                    <ShieldAlert className="h-4 w-4 text-status-danger" />
                  }
                  rightIcon={<ArrowRight className="h-4 w-4 text-muted" />}
                >
                  Launch Red-Team Scan
                </Button>
              </Link>
            </CardContent>
          </Card>
        </section>

        {/* Recent Experiments Table */}
        <section aria-label="Recent Experiments">
          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <div>
                <CardTitle>Recent Experiments</CardTitle>
                <CardDescription>
                  Click a workflow shortcut to inspect evaluations, security findings, or statistical verdicts.
                </CardDescription>
              </div>
              <Link to="/testing">
                <Button size="sm" leftIcon={<FlaskConical className="h-3.5 w-3.5" />}>
                  New Experiment
                </Button>
              </Link>
            </CardHeader>
            <CardContent className="p-0">
              {experimentsQuery.isLoading ? (
                <div className="p-6">
                  <SkeletonTable rows={4} columns={6} />
                </div>
              ) : experiments.length === 0 ? (
                <div className="p-6">
                  <EmptyState
                    icon={<FlaskConical className="h-5 w-5" />}
                    title="No experiments recorded"
                    description="Create a model test in Model Testing to populate your evaluation console."
                  />
                </div>
              ) : (
                <TableContainer className="rounded-t-none border-x-0 border-b-0">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Name</TableHead>
                        <TableHead>Type</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead>Dataset Hash</TableHead>
                        <TableHead>Created</TableHead>
                        <TableHead className="text-right">Open</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {experiments.slice(0, 10).map((exp) => (
                        <TableRow key={exp.id}>
                          <TableCell className="font-medium">
                            {exp.name}
                          </TableCell>
                          <TableCell>
                            <Badge variant="neutral">{exp.experiment_type}</Badge>
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant={statusBadgeVariant(exp.status)}
                              dot
                              className={
                                exp.status === "running"
                                  ? "animate-pulse"
                                  : undefined
                              }
                            >
                              {exp.status}
                            </Badge>
                          </TableCell>
                          <TableCell className="font-mono text-xs text-muted">
                            {truncateHash(exp.dataset_hash, 12)}
                          </TableCell>
                          <TableCell className="font-mono text-xs text-muted tabular-nums">
                            {formatDateTime(exp.created_at)}
                          </TableCell>
                          <TableCell>
                            <div className="flex items-center justify-end gap-1.5">
                              <Link to={`/benchmarks?experiment=${exp.id}`}>
                                <Button size="sm" variant="ghost">
                                  Benchmarks
                                </Button>
                              </Link>
                              <Link to={`/red-teaming?experiment=${exp.id}`}>
                                <Button size="sm" variant="ghost">
                                  Red Team
                                </Button>
                              </Link>
                              <Link to={`/comparison?experiment=${exp.id}`}>
                                <Button size="sm" variant="ghost">
                                  Compare
                                </Button>
                              </Link>
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </CardContent>
          </Card>
        </section>
      </div>
    </AppShell>
  );
}

export default EvaluationCenterPage;
