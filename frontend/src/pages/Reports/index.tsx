import { useMemo, useState } from "react";
import {
  Download,
  FileBarChart2,
  FileCode2,
  FilePlus2,
  FileSpreadsheet,
  FileText,
  Search,
  Trash2,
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
  useDeleteReport,
  useExperiments,
  useGenerateReport,
  useLeaderboard,
  useMetricsSummary,
  useRedTeamSummary,
  useReportFormats,
  useReports,
} from "@/hooks";
import { ApiError } from "@/services/api";
import {
  downloadReportFile,
  exportLeaderboardCsvSnapshot,
  exportReportJsonSnapshot,
} from "@/services/reports";
import type { Experiment, Report, ReportFormat, UUID } from "@/types";
import {
  formatDateTime,
  formatLatency,
  formatPercent,
  formatScore,
  statusBadgeVariant,
  truncateHash,
} from "@/utils/format";

function errInfo(error: unknown): { message: string; errorCode?: string } {
  if (error instanceof ApiError) {
    return { message: error.detail, errorCode: error.errorCode };
  }
  return { message: error instanceof Error ? error.message : "Request failed." };
}

function formatBadgeVariant(
  fmt: ReportFormat
): "info" | "success" | "warning" | "neutral" {
  switch (fmt) {
    case "html":
      return "info";
    case "json":
      return "neutral";
    case "csv":
      return "success";
    case "pdf":
      return "warning";
  }
}

export function ReportsPage(): JSX.Element {
  const [search, setSearch] = useState("");
  const [selectedExp, setSelectedExp] = useState<Experiment | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [modalExpId, setModalExpId] = useState<UUID | "">("");
  const [modalTitle, setModalTitle] = useState("");
  const [modalFormat, setModalFormat] = useState<ReportFormat>("html");
  const [actionError, setActionError] = useState<{
    message: string;
    errorCode?: string;
  } | null>(null);
  const [downloadingId, setDownloadingId] = useState<UUID | null>(null);

  const experimentsQuery = useExperiments({ limit: 100 });
  const reportsQuery = useReports({ limit: 50 });
  const formatsQuery = useReportFormats();
  const generateMutation = useGenerateReport();
  const deleteMutation = useDeleteReport();

  const metricsQuery = useMetricsSummary(selectedExp?.id ?? null);
  const redTeamQuery = useRedTeamSummary(selectedExp?.id ?? null);
  const leaderboardQuery = useLeaderboard(selectedExp?.id ?? null);

  const experimentById = useMemo(() => {
    const map = new Map<UUID, Experiment>();
    for (const exp of experimentsQuery.data?.items ?? []) {
      map.set(exp.id, exp);
    }
    return map;
  }, [experimentsQuery.data?.items]);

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

  const pdfAvailability = useMemo(() => {
    return (formatsQuery.data ?? []).find((f) => f.format === "pdf") ?? null;
  }, [formatsQuery.data]);

  const topEntry = leaderboardQuery.data?.[0] ?? null;

  const openGenerateModal = (exp?: Experiment): void => {
    setActionError(null);
    const target = exp ?? selectedExp ?? experimentsQuery.data?.items[0] ?? null;
    setModalExpId(target?.id ?? "");
    setModalTitle(target ? `${target.name} Audit Report` : "AgentProof Audit Report");
    setModalFormat("html");
    setModalOpen(true);
  };

  const handleGenerate = async (): Promise<void> => {
    if (!modalExpId || !modalTitle.trim()) return;
    setActionError(null);
    try {
      await generateMutation.mutateAsync({
        experimentId: modalExpId,
        payload: {
          title: modalTitle.trim(),
          format: modalFormat,
        },
      });
      setModalOpen(false);
    } catch (error) {
      setActionError(errInfo(error));
    }
  };

  const handleQuickGenerate = async (fmt: ReportFormat): Promise<void> => {
    if (!selectedExp) return;
    setActionError(null);
    try {
      const report = await generateMutation.mutateAsync({
        experimentId: selectedExp.id,
        payload: {
          title: `${selectedExp.name} (${fmt.toUpperCase()})`,
          format: fmt,
        },
      });
      await downloadReportFile(report);
    } catch (error) {
      setActionError(errInfo(error));
    }
  };

  const handleDownload = async (report: Report): Promise<void> => {
    setActionError(null);
    setDownloadingId(report.id);
    try {
      await downloadReportFile(report);
    } catch (error) {
      setActionError(errInfo(error));
    } finally {
      setDownloadingId(null);
    }
  };

  const handleDelete = async (reportId: UUID): Promise<void> => {
    setActionError(null);
    try {
      await deleteMutation.mutateAsync(reportId);
    } catch (error) {
      setActionError(errInfo(error));
    }
  };

  const handleExportJsonSnapshot = (): void => {
    if (!selectedExp) return;
    exportReportJsonSnapshot({
      generated_at: new Date().toISOString(),
      experiment: selectedExp,
      metrics_summary: metricsQuery.data ?? null,
      red_team_summary: redTeamQuery.data ?? null,
      leaderboard: leaderboardQuery.data ?? [],
    });
  };

  const handleExportCsvSnapshot = (): void => {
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

        {reportsQuery.isError && (
          <ErrorAlert
            {...errInfo(reportsQuery.error)}
            onRetry={() => void reportsQuery.refetch()}
          />
        )}

        {actionError && (
          <ErrorAlert
            message={actionError.message}
            errorCode={actionError.errorCode}
            onRetry={() => setActionError(null)}
          />
        )}

        {/* Generated Reports Archive */}
        <Card>
          <CardHeader className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Generated Reports Archive</CardTitle>
              <CardDescription>
                Server-side reproducible evaluation, security, and comparison reports.
              </CardDescription>
            </div>
            <div className="flex items-center gap-2">
              {pdfAvailability && (
                <Badge variant={pdfAvailability.available ? "success" : "warning"}>
                  PDF: {pdfAvailability.available ? "Available" : "Unavailable (use HTML)"}
                </Badge>
              )}
              <Button
                size="sm"
                leftIcon={<FilePlus2 className="h-3.5 w-3.5" />}
                onClick={() => openGenerateModal()}
                disabled={(experimentsQuery.data?.items.length ?? 0) === 0}
              >
                Generate Report
              </Button>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            {reportsQuery.isLoading ? (
              <div className="p-6">
                <SkeletonTable rows={4} columns={5} />
              </div>
            ) : (reportsQuery.data?.items.length ?? 0) === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={<FileText className="h-5 w-5" />}
                  title="No reports generated yet"
                  description="Generate a JSON, CSV, HTML, or PDF audit report from any experiment."
                  actionLabel={
                    (experimentsQuery.data?.items.length ?? 0) > 0
                      ? "Generate First Report"
                      : undefined
                  }
                  onAction={
                    (experimentsQuery.data?.items.length ?? 0) > 0
                      ? () => openGenerateModal()
                      : undefined
                  }
                />
              </div>
            ) : (
              <TableContainer className="rounded-t-none border-x-0 border-b-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Title</TableHead>
                      <TableHead>Experiment</TableHead>
                      <TableHead>Format</TableHead>
                      <TableHead>Generated</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(reportsQuery.data?.items ?? []).map((report) => {
                      const exp = experimentById.get(report.experiment_id);
                      return (
                        <TableRow key={report.id}>
                          <TableCell className="font-medium">{report.title}</TableCell>
                          <TableCell className="text-xs text-muted">
                            {exp?.name ??
                              report.summary_json.experiment_name ??
                              report.experiment_id.slice(0, 8)}
                          </TableCell>
                          <TableCell>
                            <Badge variant={formatBadgeVariant(report.format)}>
                              {report.format.toUpperCase()}
                            </Badge>
                          </TableCell>
                          <TableCell className="font-mono text-xs text-muted tabular-nums">
                            {formatDateTime(report.generated_at)}
                          </TableCell>
                          <TableCell className="text-right">
                            <div className="inline-flex items-center gap-1.5">
                              <Button
                                size="sm"
                                variant="secondary"
                                leftIcon={<Download className="h-3.5 w-3.5" />}
                                isLoading={downloadingId === report.id}
                                onClick={() => void handleDownload(report)}
                              >
                                Download
                              </Button>
                              <Button
                                size="sm"
                                variant="ghost"
                                aria-label={`Delete report ${report.title}`}
                                isLoading={
                                  deleteMutation.isPending &&
                                  deleteMutation.variables === report.id
                                }
                                onClick={() => void handleDelete(report.id)}
                              >
                                <Trash2 className="h-3.5 w-3.5 text-status-danger" />
                              </Button>
                            </div>
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </CardContent>
        </Card>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Experiment History Table */}
          <Card className="lg:col-span-2">
            <CardHeader className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle>Experiment History</CardTitle>
                <CardDescription>
                  Select an experiment to preview reliability metrics and export reports.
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
                          <TableCell className="font-medium">{exp.name}</TableCell>
                          <TableCell>
                            <Badge variant="neutral">{exp.experiment_type}</Badge>
                          </TableCell>
                          <TableCell>
                            <Badge variant={statusBadgeVariant(exp.status)} dot>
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
                  description="Click any row in Experiment History to inspect summary metrics and export reports."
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
                      Server-Side Export &amp; Archive
                    </p>
                    <div className="grid grid-cols-2 gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={<FileCode2 className="h-3.5 w-3.5" />}
                        isLoading={generateMutation.isPending}
                        onClick={() => void handleQuickGenerate("json")}
                      >
                        JSON
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={<FileSpreadsheet className="h-3.5 w-3.5" />}
                        isLoading={generateMutation.isPending}
                        onClick={() => void handleQuickGenerate("csv")}
                      >
                        CSV
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={<Download className="h-3.5 w-3.5" />}
                        isLoading={generateMutation.isPending}
                        onClick={() => void handleQuickGenerate("html")}
                      >
                        HTML
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={<Download className="h-3.5 w-3.5" />}
                        isLoading={generateMutation.isPending}
                        disabled={pdfAvailability !== null && !pdfAvailability.available}
                        onClick={() => void handleQuickGenerate("pdf")}
                      >
                        PDF
                      </Button>
                    </div>
                    {pdfAvailability && !pdfAvailability.available && (
                      <p className="text-[11px] text-muted">
                        WeasyPrint is unavailable in this environment. Export HTML for crisp browser Print-to-PDF.
                      </p>
                    )}
                  </div>

                  <div className="space-y-2 border-t border-border pt-4">
                    <p className="text-xs font-medium text-muted">
                      Instant Client Snapshots
                    </p>
                    <div className="grid grid-cols-2 gap-2">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={handleExportJsonSnapshot}
                      >
                        Summary JSON
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={handleExportCsvSnapshot}
                      >
                        Leaderboard CSV
                      </Button>
                    </div>
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Generate Report Modal */}
        <Modal
          open={modalOpen}
          onClose={() => setModalOpen(false)}
          title="Generate Audit Report"
          description="Create a reproducible server-side report stored in the Reports archive."
          footer={
            <>
              <Button variant="ghost" size="sm" onClick={() => setModalOpen(false)}>
                Cancel
              </Button>
              <Button
                size="sm"
                isLoading={generateMutation.isPending}
                disabled={!modalExpId || !modalTitle.trim()}
                onClick={() => void handleGenerate()}
              >
                Generate Report
              </Button>
            </>
          }
        >
          <div className="space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="report-experiment"
                className="text-xs font-medium text-muted"
              >
                Experiment
              </label>
              <select
                id="report-experiment"
                value={modalExpId}
                onChange={(e) => {
                  const nextId = e.target.value as UUID;
                  setModalExpId(nextId);
                  const exp = experimentById.get(nextId);
                  if (exp) {
                    setModalTitle(`${exp.name} Audit Report`);
                  }
                }}
                className="w-full rounded-control border border-border bg-canvas px-3 py-2 text-sm text-foreground"
              >
                {(experimentsQuery.data?.items ?? []).map((exp) => (
                  <option key={exp.id} value={exp.id}>
                    {exp.name} ({exp.status})
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="report-title" className="text-xs font-medium text-muted">
                Report Title
              </label>
              <input
                id="report-title"
                value={modalTitle}
                onChange={(e) => setModalTitle(e.target.value)}
                placeholder="e.g., Customer Support Chatbot Audit v1.0"
                className="w-full rounded-control border border-border bg-canvas px-3 py-2 text-sm text-foreground"
              />
            </div>

            <div className="space-y-1.5">
              <span className="text-xs font-medium text-muted">Export Format</span>
              <div className="grid grid-cols-2 gap-2">
                {(["html", "json", "csv", "pdf"] as ReportFormat[]).map((fmt) => {
                  const avail =
                    (formatsQuery.data ?? []).find((f) => f.format === fmt)?.available ??
                    fmt !== "pdf";
                  const selected = modalFormat === fmt;
                  return (
                    <button
                      key={fmt}
                      type="button"
                      disabled={!avail}
                      onClick={() => setModalFormat(fmt)}
                      className={`flex items-center justify-between rounded-control border px-3 py-2 text-xs font-medium transition-colors ${
                        selected
                          ? "border-accent bg-accent/10 text-foreground"
                          : "border-border bg-canvas text-muted hover:text-foreground"
                      } ${!avail ? "cursor-not-allowed opacity-50" : ""}`}
                    >
                      <span>{fmt.toUpperCase()}</span>
                      {fmt === "pdf" && (
                        <Badge variant={avail ? "success" : "warning"}>
                          {avail ? "Ready" : "Unavailable"}
                        </Badge>
                      )}
                    </button>
                  );
                })}
              </div>
              {pdfAvailability && !pdfAvailability.available && (
                <p className="text-[11px] text-muted">{pdfAvailability.reason}</p>
              )}
            </div>
          </div>
        </Modal>
      </div>
    </AppShell>
  );
}

export default ReportsPage;
