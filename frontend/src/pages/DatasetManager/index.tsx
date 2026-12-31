import { useState, type DragEvent, type FormEvent } from "react";
import {
  Check,
  Copy,
  Database,
  Eye,
  Trash2,
  Upload,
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
  useDatasetItems,
  useDatasets,
  useDeleteDataset,
  useUploadDataset,
} from "@/hooks";
import { ApiError } from "@/services/api";
import type { Dataset } from "@/types";
import {
  formatBytes,
  formatDateTime,
  truncateHash,
} from "@/utils/format";

const ALLOWED_EXTENSIONS = [".csv", ".json", ".jsonl"];

function errInfo(error: unknown): { message: string; code?: string } {
  if (error instanceof ApiError) {
    return { message: error.detail, code: error.errorCode };
  }
  return { message: error instanceof Error ? error.message : "Request failed." };
}

export function DatasetManagerPage(): JSX.Element {
  const [uploadOpen, setUploadOpen] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [tags, setTags] = useState("");
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const [inspectTarget, setInspectTarget] = useState<Dataset | null>(null);
  const [itemsOffset, setItemsOffset] = useState(0);
  const [deleteTarget, setDeleteTarget] = useState<Dataset | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const datasetsQuery = useDatasets({ limit: 100 });
  const uploadMutation = useUploadDataset();
  const deleteMutation = useDeleteDataset();
  const itemsQuery = useDatasetItems(inspectTarget?.id ?? null, {
    limit: 20,
    offset: itemsOffset,
  });

  const datasets = datasetsQuery.data?.items ?? [];

  const validateAndSelectFile = (candidate: File | null): void => {
    setUploadError(null);
    if (!candidate) {
      setFile(null);
      return;
    }
    const lower = candidate.name.toLowerCase();
    const valid = ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
    if (!valid) {
      setUploadError("Unsupported file type. Upload a .csv, .json, or .jsonl file.");
      return;
    }
    setFile(candidate);
    if (!name.trim()) {
      setName(candidate.name.replace(/\.(csv|json|jsonl)$/i, ""));
    }
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>): void => {
    event.preventDefault();
    setIsDragging(false);
    validateAndSelectFile(event.dataTransfer.files?.[0] ?? null);
  };

  const handleUploadSubmit = async (event: FormEvent): Promise<void> => {
    event.preventDefault();
    setUploadError(null);
    if (!file) {
      setUploadError("Select a dataset file to upload.");
      return;
    }
    if (!name.trim()) {
      setUploadError("Provide a dataset name.");
      return;
    }
    try {
      await uploadMutation.mutateAsync({
        file,
        name: name.trim(),
        description: description.trim() || undefined,
        tags: tags.trim() || undefined,
      });
      setUploadOpen(false);
      setFile(null);
      setName("");
      setDescription("");
      setTags("");
    } catch (error) {
      setUploadError(errInfo(error).message);
    }
  };

  const handleCopyHash = async (dataset: Dataset): Promise<void> => {
    try {
      await navigator.clipboard.writeText(dataset.content_hash);
      setCopiedId(dataset.id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      // Clipboard API unavailable in non-secure context
    }
  };

  return (
    <AppShell
      title="Dataset Manager"
      breadcrumb="Datasets"
      headerActions={
        <Button
          size="sm"
          leftIcon={<Upload className="h-3.5 w-3.5" />}
          onClick={() => {
            setUploadError(null);
            setUploadOpen(true);
          }}
        >
          Upload Dataset
        </Button>
      }
    >
      <div className="space-y-6">
        {datasetsQuery.isError && (
          <ErrorAlert
            {...errInfo(datasetsQuery.error)}
            onRetry={() => void datasetsQuery.refetch()}
          />
        )}

        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>Evaluation Datasets</CardTitle>
              <CardDescription>
                Immutable SHA-256 content hashes guarantee reproducible benchmarks across experiment runs.
              </CardDescription>
            </div>
            <Badge variant="neutral">
              {datasetsQuery.data?.total ?? 0} total
            </Badge>
          </CardHeader>
          <CardContent className="p-0">
            {datasetsQuery.isLoading ? (
              <div className="p-6">
                <SkeletonTable rows={5} columns={6} />
              </div>
            ) : datasets.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={<Database className="h-5 w-5" />}
                  title="No datasets uploaded"
                  description="Upload a CSV, JSON, or JSONL evaluation dataset to benchmark and compare your models."
                  actionLabel="Upload Dataset"
                  onAction={() => setUploadOpen(true)}
                />
              </div>
            ) : (
              <TableContainer className="rounded-t-none border-x-0 border-b-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Name</TableHead>
                      <TableHead>Format</TableHead>
                      <TableHead className="text-right">Rows</TableHead>
                      <TableHead className="text-right">Size</TableHead>
                      <TableHead>SHA-256</TableHead>
                      <TableHead>Created</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {datasets.map((ds) => (
                      <TableRow key={ds.id}>
                        <TableCell>
                          <p className="font-medium text-foreground">{ds.name}</p>
                          {ds.tags.length > 0 && (
                            <div className="mt-1 flex flex-wrap gap-1">
                              {ds.tags.map((tag) => (
                                <Badge key={tag} variant="neutral">
                                  {tag}
                                </Badge>
                              ))}
                            </div>
                          )}
                        </TableCell>
                        <TableCell>
                          <Badge variant="info" className="uppercase">
                            {ds.format}
                          </Badge>
                        </TableCell>
                        <TableCell numeric>{ds.row_count}</TableCell>
                        <TableCell numeric className="text-xs text-muted">
                          {formatBytes(ds.file_size_bytes)}
                        </TableCell>
                        <TableCell>
                          <button
                            type="button"
                            onClick={() => void handleCopyHash(ds)}
                            className="inline-flex items-center gap-1.5 font-mono text-xs text-muted hover:text-foreground"
                            title="Copy full SHA-256 hash"
                          >
                            {truncateHash(ds.content_hash, 12)}
                            {copiedId === ds.id ? (
                              <Check className="h-3.5 w-3.5 text-status-success" />
                            ) : (
                              <Copy className="h-3 w-3" />
                            )}
                          </button>
                        </TableCell>
                        <TableCell className="font-mono text-xs text-muted tabular-nums">
                          {formatDateTime(ds.created_at)}
                        </TableCell>
                        <TableCell>
                          <div className="flex items-center justify-end gap-1">
                            <Button
                              size="sm"
                              variant="ghost"
                              aria-label={`Inspect ${ds.name}`}
                              onClick={() => {
                                setItemsOffset(0);
                                setInspectTarget(ds);
                              }}
                            >
                              <Eye className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              aria-label={`Delete ${ds.name}`}
                              onClick={() => setDeleteTarget(ds)}
                            >
                              <Trash2 className="h-3.5 w-3.5 text-status-danger" />
                            </Button>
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
      </div>

      {/* Upload Dataset Modal */}
      <Modal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        title="Upload Evaluation Dataset"
        description="Accepts .csv, .json, or .jsonl files."
        footer={
          <>
            <Button variant="secondary" onClick={() => setUploadOpen(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              form="ap-dataset-upload"
              isLoading={uploadMutation.isPending}
            >
              Upload
            </Button>
          </>
        }
      >
        <form
          id="ap-dataset-upload"
          className="space-y-4"
          onSubmit={handleUploadSubmit}
        >
          {uploadError && (
            <ErrorAlert title="Upload error" message={uploadError} />
          )}

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            className={`flex flex-col items-center justify-center rounded-card border border-dashed p-6 text-center transition-colors ${
              isDragging
                ? "border-accent bg-accent/10"
                : "border-border bg-canvas/50"
            }`}
          >
            <Upload className="mb-2 h-6 w-6 text-accent" aria-hidden="true" />
            <p className="text-xs text-foreground">
              {file
                ? `${file.name} (${formatBytes(file.size)})`
                : "Drag and drop a .csv, .json, or .jsonl file here"}
            </p>
            <label className="mt-3 cursor-pointer rounded-control border border-border bg-elevated px-3 py-1.5 text-xs font-medium text-foreground hover:bg-elevated/80">
              Browse file
              <input
                type="file"
                accept=".csv,.json,.jsonl"
                className="sr-only"
                onChange={(e) =>
                  validateAndSelectFile(e.target.files?.[0] ?? null)
                }
              />
            </label>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium text-muted">Name</label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Customer Support Eval"
              className="w-full rounded-control border border-border bg-canvas px-3 py-2 text-xs text-foreground"
            />
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium text-muted">
              Description (optional)
            </label>
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Short description of dataset scope"
              className="w-full rounded-control border border-border bg-canvas px-3 py-2 text-xs text-foreground"
            />
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium text-muted">
              Tags (comma-separated)
            </label>
            <input
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="qa, support, smoke"
              className="w-full rounded-control border border-border bg-canvas px-3 py-2 font-mono text-xs text-foreground"
            />
          </div>
        </form>
      </Modal>

      {/* Dataset Preview Modal */}
      <Modal
        open={Boolean(inspectTarget)}
        onClose={() => setInspectTarget(null)}
        title={`Dataset Preview — ${inspectTarget?.name ?? ""}`}
        description={`${inspectTarget?.row_count ?? 0} total items · SHA ${truncateHash(inspectTarget?.content_hash, 16)}`}
        className="max-w-3xl"
        footer={
          <div className="flex w-full items-center justify-between">
            <span className="font-mono text-xs text-muted tabular-nums">
              Showing {itemsOffset + 1}–
              {Math.min(
                itemsOffset + 20,
                itemsQuery.data?.total ?? 0
              )}{" "}
              of {itemsQuery.data?.total ?? 0}
            </span>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="secondary"
                disabled={itemsOffset === 0}
                onClick={() => setItemsOffset((v) => Math.max(0, v - 20))}
              >
                Previous
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={
                  itemsOffset + 20 >= (itemsQuery.data?.total ?? 0)
                }
                onClick={() => setItemsOffset((v) => v + 20)}
              >
                Next
              </Button>
            </div>
          </div>
        }
      >
        {itemsQuery.isLoading ? (
          <SkeletonTable rows={4} columns={4} />
        ) : (
          <div className="max-h-96 overflow-y-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>#</TableHead>
                  <TableHead>Prompt</TableHead>
                  <TableHead>Expected Answer</TableHead>
                  <TableHead>Category</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {(itemsQuery.data?.items ?? []).map((item) => (
                  <TableRow key={item.id}>
                    <TableCell numeric className="text-xs text-muted">
                      {item.position}
                    </TableCell>
                    <TableCell className="max-w-xs font-mono text-xs">
                      {item.prompt}
                    </TableCell>
                    <TableCell className="max-w-xs text-xs text-muted">
                      {item.expected_answer ?? "—"}
                    </TableCell>
                    <TableCell>
                      {item.category ? (
                        <Badge variant="neutral">{item.category}</Badge>
                      ) : (
                        "—"
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete Dataset"
        description={`Are you sure you want to delete "${deleteTarget?.name ?? ""}"? This cannot be undone.`}
        footer={
          <>
            <Button variant="secondary" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              isLoading={deleteMutation.isPending}
              onClick={async () => {
                if (!deleteTarget) return;
                await deleteMutation.mutateAsync(deleteTarget.id);
                setDeleteTarget(null);
              }}
            >
              Delete Dataset
            </Button>
          </>
        }
      >
        <p className="font-mono text-xs text-muted">
          SHA-256: {deleteTarget?.content_hash}
        </p>
      </Modal>
    </AppShell>
  );
}

export default DatasetManagerPage;
