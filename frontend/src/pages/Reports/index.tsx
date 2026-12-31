import { useMemo, useState } from "react";
import {
  Download,
  FileBarChart2,
  FileCode2,
  FileSpreadsheet,
  FileText,
  Search,
} from "lucide-react";
import { AppShell } from "@/components/layout";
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
  useLeaderboard,
  useMetricsSummary,
  useRedTeamSummary,
} from "@/hooks";
import { ApiError } from "@/services/api";
import {
  exportLeaderboardCsvSnapshot,
  exportReportJsonSnapshot,
} from "@/services/reports";
import type { Experiment } from "@/types";
import {
  formatDateTime,
  formatLatency,
  formatPercent,
  formatScore,
  statusBadgeVariant,
  truncateHash,
} from "@/utils/format";

function errInfo(error: unknown): { message: string; code?: string } {
  if (error instanceof ApiError) {
    return { message: error.detail, code: error.errorCode };
  }
  return { message: error instanceof Error ? error.message : "Request failed." };
}

export function ReportsPage(): JSX.Element {
  const [search, setSearch] = useState("");
  const [selectedExp, setSelectedExp] = useState<Experiment | null>(null);

  const experimentsQuery = useExperiments({ limit: 100 });
  const metricsQuery = useMetricsSummary(selectedExp?.id ?? null);
  const redTeamQuery = useRedTeamSummary(selectedExp?.id ?? null);
  const leaderboardQuery = useLeaderboard(selectedExp?.id ?? null);

  const filteredExperiments = useMemo(() => {
    const items = experimentsQuery.data?.items ?? [];
    if (!search.trim()) return items;
    const term = search.trim().toLowerCase();
    return items.filter(
      (exp) =>
        exp.name.toLowerCase().includes(term) ||
        exp.experiment_type.toLowerCase().includes(term) ||
        exp.status.toLowerCase().includes(term)
    );
  }, [experimentsQuery.data?.items, search]);

  const topEntry = leaderboardQuery.data?.[0] ?? null;

  const handleExportJson = (): void => {
    if (!selectedExp) return;
    exportReportJsonSnapshot({
      generated_at: new Date().toISOString(),
      experiment: selectedExp,
      metrics_summary: metricsQuery.data ?? null,
      red_team_summary: redTeamQuery.data ?? null,
      leaderboard: leaderboardQuery.data ?? [],
    });
  };

  const handleExportCsv = (): void => {
    if (!selectedExp) return;
    exportLeaderboardCsvSnapshot(selectedExp, leaderboardQuery.data ?? []);
  };

  return (
    <AppShell title="Reports" breadcrumb="Exports">
      <div className="space-y-6">
        {experimentsQuery.isError && (
          <ErrorAlert
            {...errInfo(experimentsQuery.error)}
            onRetry={() => void experimentsQuery.refetch()}
          />
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Experiment History Table */}
          <Card className="lg:col-span-2">
            <CardHeader className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle>Experiment History</CardTitle>
                <CardDescription>
                  Select an experiment to preview reliability metrics and export snapshots.
                </CardDescription>
              </div>
              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-muted" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search experiments..."
                  className="w-48 rounded-control border border-border bg-canvas py-1.5 pl-8 pr-3 text-xs text-foreground"
                />
              </div>
            </CardHeader>
            <CardContent className="p-0">
              {experimentsQuery.isLoading ? (
                <div className="p-6">
                  <SkeletonTable rows={5} columns={5} />
                </div>
              ) : filteredExperiments.length === 0 ? (
                <div className="p-6">
                  <EmptyState
                    icon={<FileBarChart2 className="h-5 w-5" />}
                    title="No matching experiments"
                    description="Run an experiment or adjust your search term."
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
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredExperiments.map((exp) => (
                        <TableRow
                          key={exp.id}
                          className={`cursor-pointer ${
                            selectedExp?.id === exp.id ? "bg-accent/10" : ""
                          }`}
                          onClick={() => setSelectedExp(exp)}
                        >
                          <TableCell className="font-medium">
                            {exp.name}
                          </TableCell>
                          <TableCell>
                            <Badge variant="neutral">
                              {exp.experiment_type}
                            </Badge>
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant={statusBadgeVariant(exp.status)}
                              dot
                            >
                              {exp.status}
                            </Badge>
                          </TableCell>
                          <TableCell className="font-mono text-xs text-muted">
                            {truncateHash(exp.dataset_hash, 10)}
                          </TableCell>
                          <TableCell className="font-mono text-xs text-muted tabular-nums">
                            {formatDateTime(exp.created_at)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </CardContent>
          </Card>

          {/* Summary Preview & Export Drawer */}
          <Card>
            <CardHeader>
              <CardTitle>Report Preview &amp; Export</CardTitle>
              <CardDescription>
                {selectedExp
                  ? selectedExp.name
                  : "Select an experiment from the table."}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {!selectedExp ? (
                <EmptyState
                  icon={<FileText className="h-5 w-5" />}
                  title="No experiment selected"
                  description="Click any row in Experiment History to inspect summary metrics and export snapshots."
                />
              ) : (
                <>
                  <div className="grid grid-cols-2 gap-3">
                    <MetricTile
                      label="Overall Score"
                      value={formatScore(metricsQuery.data?.overall_mean_score)}
                    />
                    <MetricTile
                      label="Defense Rate"
                      value={formatPercent(redTeamQuery.data?.pass_rate)}
                    />
                    <MetricTile
                      label="Evaluations"
                      value={metricsQuery.data?.total_evaluations ?? 0}
                    />
                    <MetricTile
                      label="Top Latency"
                      value={formatLatency(topEntry?.median_latency_ms)}
                    />
                  </div>

                  <div className="space-y-2 border-t border-border pt-4">
                    <p className="text-xs font-medium text-muted">
                      Client-Side Snapshots (Ready)
                    </p>
                    <div className="grid grid-cols-2 gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={<FileCode2 className="h-3.5 w-3.5" />}
                        onClick={handleExportJson}
                      >
                        JSON
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={<FileSpreadsheet className="h-3.5 w-3.5" />}
                        onClick={handleExportCsv}
                      >
                        CSV
                      </Button>
                    </div>
                  </div>

                  <div className="space-y-2 border-t border-border pt-4">
                    <div className="flex items-center justify-between">
                      <p className="text-xs font-medium text-muted">
                        Server-Side Exports
                      </p>
                      <Badge variant="warning">Prompt 10</Badge>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled
                        leftIcon={<Download className="h-3.5 w-3.5" />}
                      >
                        HTML
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled
                        leftIcon={<Download className="h-3.5 w-3.5" />}
                      >
                        PDF
                      </Button>
                    </div>
                    <p className="text-[11px] text-muted">
                      Server-side PDF and standalone HTML report generation will be connected in Prompt 10.
                    </p>
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}

export default ReportsPage;
