import { useMemo, useState, type FormEvent } from "react";
import {
  CheckCircle2,
  FlaskConical,
  Pencil,
  Play,
  Plus,
  Server,
  Trash2,
  XCircle,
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
  useCreateExperiment,
  useCreateModel,
  useDatasets,
  useDeleteModel,
  useExperiment,
  useExperimentRuns,
  useModels,
  useRunExperiment,
  useUpdateModel,
} from "@/hooks";
import { ApiError } from "@/services/api";
import type {
  ExperimentRun,
  LLMModel,
  ModelProvider,
  UUID,
} from "@/types";
import { cn } from "@/utils/cn";
import { formatLatency, statusBadgeVariant } from "@/utils/format";

type TabId = "runner" | "registry";

const PROVIDERS: readonly ModelProvider[] = [
  "local",
  "huggingface",
  "openai_compatible",
  "ollama",
  "vllm",
];

const ENV_VAR_REGEX = /^[A-Z][A-Z0-9_]*$/;

interface ModelFormState {
  name: string;
  display_name: string;
  provider: ModelProvider;
  model_identifier: string;
  version_checkpoint: string;
  api_key_env_var: string;
  base_url: string;
  description: string;
  is_active: boolean;
}

const EMPTY_MODEL_FORM: ModelFormState = {
  name: "",
  display_name: "",
  provider: "local",
  model_identifier: "",
  version_checkpoint: "",
  api_key_env_var: "",
  base_url: "",
  description: "",
  is_active: true,
};

function getErrorMsg(error: unknown): { message: string; code?: string } {
  if (error instanceof ApiError) {
    return { message: error.detail, code: error.errorCode };
  }
  return {
    message: error instanceof Error ? error.message : "Operation failed.",
  };
}

export function ModelTestingPage(): JSX.Element {
  const [activeTab, setActiveTab] = useState<TabId>("runner");

  // Registry modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [editingModel, setEditingModel] = useState<LLMModel | null>(null);
  const [formState, setFormState] = useState<ModelFormState>(EMPTY_MODEL_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<LLMModel | null>(null);

  // Runner state
  const [experimentName, setExperimentName] = useState("Side-by-Side Prompt Test");
  const [selectedModelIds, setSelectedModelIds] = useState<UUID[]>([]);
  const [inputMode, setInputMode] = useState<"prompts" | "dataset">("prompts");
  const [prompts, setPrompts] = useState<string[]>([
    "Explain the difference between precision and recall in two sentences.",
  ]);
  const [datasetId, setDatasetId] = useState<string>("");
  const [promptTemplate, setPromptTemplate] = useState("");
  const [temperature, setTemperature] = useState("0.2");
  const [maxTokens, setMaxTokens] = useState("512");
  const [runnerError, setRunnerError] = useState<string | null>(null);
  const [activeExperimentId, setActiveExperimentId] = useState<UUID | null>(null);

  const modelsQuery = useModels({ limit: 100 });
  const datasetsQuery = useDatasets({ limit: 100 });
  const createModelMutation = useCreateModel();
  const updateModelMutation = useUpdateModel();
  const deleteModelMutation = useDeleteModel();
  const createExpMutation = useCreateExperiment();
  const runExpMutation = useRunExperiment();

  const expDetailQuery = useExperiment(activeExperimentId);
  const isExpActive =
    expDetailQuery.data?.status === "pending" ||
    expDetailQuery.data?.status === "running";
  const runsQuery = useExperimentRuns(
    activeExperimentId,
    { limit: 200 },
    isExpActive
  );

  const models = modelsQuery.data?.items ?? [];
  const datasets = datasetsQuery.data?.items ?? [];
  const modelById = useMemo(
    () => new Map(models.map((m) => [m.id, m])),
    [models]
  );

  const groupedRuns = useMemo(() => {
    const groups = new Map<string, ExperimentRun[]>();
    for (const run of runsQuery.data?.items ?? []) {
      const list = groups.get(run.prompt_rendered) ?? [];
      list.push(run);
      groups.set(run.prompt_rendered, list);
    }
    return Array.from(groups.entries());
  }, [runsQuery.data?.items]);

  const openCreateModal = (): void => {
    setEditingModel(null);
    setFormState(EMPTY_MODEL_FORM);
    setFormError(null);
    setModalOpen(true);
  };

  const openEditModal = (model: LLMModel): void => {
    setEditingModel(model);
    setFormState({
      name: model.name,
      display_name: model.display_name,
      provider: model.provider,
      model_identifier: model.model_identifier,
      version_checkpoint: model.version_checkpoint ?? "",
      api_key_env_var: model.api_key_env_var ?? "",
      base_url: model.base_url ?? "",
      description: model.description ?? "",
      is_active: model.is_active,
    });
    setFormError(null);
    setModalOpen(true);
  };

  const handleSaveModel = async (event: FormEvent): Promise<void> => {
    event.preventDefault();
    setFormError(null);

    if (
      formState.api_key_env_var.trim() &&
      !ENV_VAR_REGEX.test(formState.api_key_env_var.trim())
    ) {
      setFormError(
        "API key env var must be an uppercase variable name (e.g. HF_TOKEN), never a raw secret."
      );
      return;
    }

    try {
      if (editingModel) {
        await updateModelMutation.mutateAsync({
          id: editingModel.id,
          payload: {
            display_name: formState.display_name.trim(),
            provider: formState.provider,
            model_identifier: formState.model_identifier.trim(),
            version_checkpoint: formState.version_checkpoint.trim() || null,
            api_key_env_var: formState.api_key_env_var.trim() || null,
            base_url: formState.base_url.trim() || null,
            description: formState.description.trim() || null,
            is_active: formState.is_active,
          },
        });
      } else {
        await createModelMutation.mutateAsync({
          name: formState.name.trim(),
          display_name: formState.display_name.trim(),
          provider: formState.provider,
          model_identifier: formState.model_identifier.trim(),
          version_checkpoint: formState.version_checkpoint.trim() || null,
          api_key_env_var: formState.api_key_env_var.trim() || null,
          base_url: formState.base_url.trim() || null,
          description: formState.description.trim() || null,
          is_active: formState.is_active,
        });
      }
      setModalOpen(false);
    } catch (error) {
      setFormError(getErrorMsg(error).message);
    }
  };

  const toggleModelSelection = (modelId: UUID): void => {
    setSelectedModelIds((prev) =>
      prev.includes(modelId)
        ? prev.filter((id) => id !== modelId)
        : [...prev, modelId]
    );
  };

  const handleLaunchRun = async (event: FormEvent): Promise<void> => {
    event.preventDefault();
    setRunnerError(null);

    if (selectedModelIds.length === 0) {
      setRunnerError("Select at least one model to run the experiment.");
      return;
    }

    const cleanedPrompts = prompts.map((p) => p.trim()).filter(Boolean);
    if (inputMode === "prompts" && cleanedPrompts.length === 0) {
      setRunnerError("Provide at least one non-empty prompt.");
      return;
    }
    if (inputMode === "dataset" && !datasetId) {
      setRunnerError("Select a dataset to run against.");
      return;
    }

    try {
      const created = await createExpMutation.mutateAsync({
        name: experimentName.trim() || "Side-by-Side Prompt Test",
        experiment_type: "testing",
        model_ids: selectedModelIds,
        dataset_id: inputMode === "dataset" ? datasetId : null,
        prompts: inputMode === "prompts" ? cleanedPrompts : undefined,
        prompt_template: promptTemplate.trim() || null,
        config_json: {
          temperature: Number(temperature) || 0,
          max_tokens: Number(maxTokens) || 512,
        },
      });
      setActiveExperimentId(created.id);
      await runExpMutation.mutateAsync(created.id);
    } catch (error) {
      setRunnerError(getErrorMsg(error).message);
    }
  };

  const isLaunching = createExpMutation.isPending || runExpMutation.isPending;

  return (
    <AppShell
      title="Model Testing"
      breadcrumb="Testing"
      statusBadge={
        expDetailQuery.data
          ? {
              label: expDetailQuery.data.status,
              variant: statusBadgeVariant(expDetailQuery.data.status),
            }
          : undefined
      }
      headerActions={
        <Button
          size="sm"
          leftIcon={<Plus className="h-3.5 w-3.5" />}
          onClick={openCreateModal}
        >
          Register Model
        </Button>
      }
    >
      <div className="space-y-6">
        {/* Tabs */}
        <div
          className="inline-flex rounded-control border border-border bg-surface p-1"
          role="tablist"
          aria-label="Model Testing Views"
        >
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "runner"}
            onClick={() => setActiveTab("runner")}
            className={cn(
              "rounded-control px-4 py-1.5 text-sm font-medium transition-colors",
              activeTab === "runner"
                ? "bg-accent text-foreground"
                : "text-muted hover:text-foreground"
            )}
          >
            Side-by-Side Runner
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "registry"}
            onClick={() => setActiveTab("registry")}
            className={cn(
              "rounded-control px-4 py-1.5 text-sm font-medium transition-colors",
              activeTab === "registry"
                ? "bg-accent text-foreground"
                : "text-muted hover:text-foreground"
            )}
          >
            Model Registry ({modelsQuery.data?.total ?? 0})
          </button>
        </div>

        {modelsQuery.isError && (
          <ErrorAlert
            {...getErrorMsg(modelsQuery.error)}
            onRetry={() => void modelsQuery.refetch()}
          />
        )}

        {activeTab === "registry" ? (
          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <div>
                <CardTitle>Registered Models</CardTitle>
                <CardDescription>
                  API keys are stored strictly as environment variable names (e.g.{" "}
                  <span className="font-mono">HF_TOKEN</span>).
                </CardDescription>
              </div>
              <Button
                size="sm"
                leftIcon={<Plus className="h-3.5 w-3.5" />}
                onClick={openCreateModal}
              >
                Register Model
              </Button>
            </CardHeader>
            <CardContent className="p-0">
              {modelsQuery.isLoading ? (
                <div className="p-6">
                  <SkeletonTable rows={4} columns={6} />
                </div>
              ) : models.length === 0 ? (
                <div className="p-6">
                  <EmptyState
                    icon={<Server className="h-5 w-5" />}
                    title="No models registered"
                    description="Register your first Hugging Face, local, or OpenAI-compatible model endpoint to begin running experiments."
                    actionLabel="Register Model"
                    onAction={openCreateModal}
                  />
                </div>
              ) : (
                <TableContainer className="rounded-t-none border-x-0 border-b-0">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Display Name</TableHead>
                        <TableHead>Provider</TableHead>
                        <TableHead>Identifier</TableHead>
                        <TableHead>Env Var</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead className="text-right">Actions</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {models.map((model) => (
                        <TableRow key={model.id}>
                          <TableCell>
                            <p className="font-medium text-foreground">
                              {model.display_name}
                            </p>
                            <p className="font-mono text-xs text-muted">
                              {model.name}
                            </p>
                          </TableCell>
                          <TableCell>
                            <Badge variant="info">{model.provider}</Badge>
                          </TableCell>
                          <TableCell className="font-mono text-xs text-muted">
                            {model.model_identifier}
                            {model.version_checkpoint
                              ? ` @ ${model.version_checkpoint}`
                              : ""}
                          </TableCell>
                          <TableCell className="font-mono text-xs text-muted">
                            {model.api_key_env_var ?? "—"}
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant={model.is_active ? "success" : "neutral"}
                              dot
                            >
                              {model.is_active ? "Active" : "Inactive"}
                            </Badge>
                          </TableCell>
                          <TableCell>
                            <div className="flex items-center justify-end gap-1">
                              <Button
                                size="sm"
                                variant="ghost"
                                aria-label={`Edit ${model.display_name}`}
                                onClick={() => openEditModal(model)}
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </Button>
                              <Button
                                size="sm"
                                variant="ghost"
                                aria-label={`Delete ${model.display_name}`}
                                onClick={() => setDeleteTarget(model)}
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
        ) : (
          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Launch Side-by-Side Experiment</CardTitle>
                <CardDescription>
                  Select 2+ models to compare outputs, latency, and token usage on identical prompts.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form className="space-y-5" onSubmit={handleLaunchRun}>
                  {runnerError && (
                    <ErrorAlert title="Validation error" message={runnerError} />
                  )}

                  <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                    <div className="space-y-1.5 md:col-span-1">
                      <label className="text-xs font-medium text-muted">
                        Experiment Name
                      </label>
                      <input
                        value={experimentName}
                        onChange={(e) => setExperimentName(e.target.value)}
                        className="w-full rounded-control border border-border bg-canvas px-3 py-2 text-sm text-foreground focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
                        placeholder="Smoke test run"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-muted">
                        Temperature
                      </label>
                      <input
                        type="number"
                        step="0.1"
                        min="0"
                        max="2"
                        value={temperature}
                        onChange={(e) => setTemperature(e.target.value)}
                        className="w-full rounded-control border border-border bg-canvas px-3 py-2 font-mono text-sm tabular-nums text-foreground focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-muted">
                        Max Tokens
                      </label>
                      <input
                        type="number"
                        step="64"
                        min="16"
                        max="8192"
                        value={maxTokens}
                        onChange={(e) => setMaxTokens(e.target.value)}
                        className="w-full rounded-control border border-border bg-canvas px-3 py-2 font-mono text-sm tabular-nums text-foreground focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
                      />
                    </div>
                  </div>

                  {/* Model selector chips */}
                  <div className="space-y-2">
                    <label className="text-xs font-medium text-muted">
                      Select Models ({selectedModelIds.length} selected)
                    </label>
                    {models.length === 0 ? (
                      <p className="text-xs text-muted">
                        No registered models yet.{" "}
                        <button
                          type="button"
                          onClick={openCreateModal}
                          className="text-accent underline"
                        >
                          Register a model
                        </button>{" "}
                        first.
                      </p>
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        {models.map((model) => {
                          const selected = selectedModelIds.includes(model.id);
                          return (
                            <button
                              key={model.id}
                              type="button"
                              onClick={() => toggleModelSelection(model.id)}
                              className={cn(
                                "inline-flex items-center gap-2 rounded-control border px-3 py-1.5 text-xs font-medium transition-colors",
                                selected
                                  ? "border-accent bg-accent/15 text-foreground"
                                  : "border-border bg-canvas text-muted hover:border-muted hover:text-foreground"
                              )}
                            >
                              <span className="h-2 w-2 rounded-full bg-current" />
                              {model.display_name}
                              <span className="font-mono text-[10px] opacity-70">
                                {model.provider}
                              </span>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  {/* Input Source */}
                  <div className="space-y-3">
                    <div className="flex items-center gap-3">
                      <span className="text-xs font-medium text-muted">
                        Input Source:
                      </span>
                      <div className="inline-flex rounded-control border border-border bg-canvas p-0.5">
                        <button
                          type="button"
                          onClick={() => setInputMode("prompts")}
                          className={cn(
                            "rounded-control px-3 py-1 text-xs font-medium",
                            inputMode === "prompts"
                              ? "bg-elevated text-foreground"
                              : "text-muted hover:text-foreground"
                          )}
                        >
                          Ad-hoc Prompts
                        </button>
                        <button
                          type="button"
                          onClick={() => setInputMode("dataset")}
                          className={cn(
                            "rounded-control px-3 py-1 text-xs font-medium",
                            inputMode === "dataset"
                              ? "bg-elevated text-foreground"
                              : "text-muted hover:text-foreground"
                          )}
                        >
                          Dataset
                        </button>
                      </div>
                    </div>

                    {inputMode === "prompts" ? (
                      <div className="space-y-2">
                        {prompts.map((promptText, idx) => (
                          <div key={idx} className="flex gap-2">
                            <textarea
                              rows={2}
                              value={promptText}
                              onChange={(e) => {
                                const next = [...prompts];
                                next[idx] = e.target.value;
                                setPrompts(next);
                              }}
                              placeholder={`Prompt #${idx + 1}`}
                              className="flex-1 rounded-control border border-border bg-canvas px-3 py-2 font-mono text-xs text-foreground focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
                            />
                            {prompts.length > 1 && (
                              <Button
                                type="button"
                                variant="ghost"
                                size="sm"
                                aria-label="Remove prompt"
                                onClick={() =>
                                  setPrompts((prev) =>
                                    prev.filter((_, i) => i !== idx)
                                  )
                                }
                              >
                                <Trash2 className="h-4 w-4 text-status-danger" />
                              </Button>
                            )}
                          </div>
                        ))}
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          leftIcon={<Plus className="h-3.5 w-3.5" />}
                          onClick={() => setPrompts((prev) => [...prev, ""])}
                        >
                          Add Prompt
                        </Button>
                      </div>
                    ) : (
                      <select
                        value={datasetId}
                        onChange={(e) => setDatasetId(e.target.value)}
                        className="w-full max-w-md rounded-control border border-border bg-canvas px-3 py-2 text-sm text-foreground focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
                      >
                        <option value="">Select a dataset...</option>
                        {datasets.map((ds) => (
                          <option key={ds.id} value={ds.id}>
                            {ds.name} ({ds.row_count} items)
                          </option>
                        ))}
                      </select>
                    )}
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-muted">
                      Optional Prompt Template (use {"{prompt}"})
                    </label>
                    <input
                      value={promptTemplate}
                      onChange={(e) => setPromptTemplate(e.target.value)}
                      placeholder="Answer concisely: {prompt}"
                      className="w-full rounded-control border border-border bg-canvas px-3 py-2 font-mono text-xs text-foreground focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
                    />
                  </div>

                  <div className="flex items-center justify-end">
                    <Button
                      type="submit"
                      isLoading={isLaunching}
                      leftIcon={<Play className="h-4 w-4" />}
                    >
                      Create &amp; Run Experiment
                    </Button>
                  </div>
                </form>
              </CardContent>
            </Card>

            {/* Side-by-Side Results */}
            <Card>
              <CardHeader className="flex-row items-center justify-between">
                <div>
                  <CardTitle>Side-by-Side Results</CardTitle>
                  <CardDescription>
                    {expDetailQuery.data
                      ? `${expDetailQuery.data.name} — ${expDetailQuery.data.run_counts.completed}/${expDetailQuery.data.run_counts.total} runs completed`
                      : "Outputs will appear here after launching an experiment."}
                  </CardDescription>
                </div>
                {expDetailQuery.data && (
                  <Badge
                    variant={statusBadgeVariant(expDetailQuery.data.status)}
                    dot
                    className={isExpActive ? "animate-pulse" : undefined}
                  >
                    {expDetailQuery.data.status}
                  </Badge>
                )}
              </CardHeader>
              <CardContent>
                {!activeExperimentId ? (
                  <EmptyState
                    icon={<FlaskConical className="h-5 w-5" />}
                    title="No active run selected"
                    description="Configure your models and prompts above, then click Create & Run Experiment."
                  />
                ) : runsQuery.isLoading ? (
                  <SkeletonTable rows={3} columns={3} />
                ) : groupedRuns.length === 0 ? (
                  <EmptyState
                    icon={<FlaskConical className="h-5 w-5" />}
                    title="Waiting for model responses"
                    description="The experiment runner executes asynchronously. Results will populate automatically."
                  />
                ) : (
                  <div className="space-y-6">
                    {groupedRuns.map(([promptText, runs]) => (
                      <div
                        key={promptText}
                        className="space-y-3 rounded-card border border-border bg-canvas/60 p-4"
                      >
                        <div className="space-y-1">
                          <span className="text-[11px] font-medium uppercase tracking-wider text-muted">
                            Prompt
                          </span>
                          <p className="font-mono text-xs text-foreground">
                            {promptText}
                          </p>
                        </div>
                        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                          {runs.map((run) => {
                            const model = modelById.get(run.model_id);
                            return (
                              <div
                                key={run.id}
                                className="flex flex-col gap-3 rounded-control border border-border bg-surface p-4"
                              >
                                <div className="flex items-center justify-between gap-2">
                                  <span className="text-sm font-semibold text-foreground">
                                    {model?.display_name ?? run.model_id.slice(0, 8)}
                                  </span>
                                  <Badge
                                    variant={statusBadgeVariant(run.status)}
                                    dot
                                  >
                                    {run.status}
                                  </Badge>
                                </div>
                                {run.status === "failed" ? (
                                  <div className="flex items-start gap-2 rounded-control border border-status-danger/30 bg-status-danger/10 p-3 text-xs text-status-danger">
                                    <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
                                    <span>
                                      {run.error_message ?? "Run failed."}
                                    </span>
                                  </div>
                                ) : (
                                  <pre className="max-h-56 overflow-y-auto whitespace-pre-wrap rounded-control border border-border bg-canvas p-3 font-mono text-xs text-foreground">
                                    {run.response_text ?? "Pending output..."}
                                  </pre>
                                )}
                                <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-muted tabular-nums">
                                  <span>Latency: {formatLatency(run.latency_ms)}</span>
                                  <span>In: {run.prompt_tokens ?? "—"} tok</span>
                                  <span>Out: {run.completion_tokens ?? "—"} tok</span>
                                  {run.status === "completed" && (
                                    <CheckCircle2 className="ml-auto h-3.5 w-3.5 text-status-success" />
                                  )}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        )}
      </div>

      {/* Register / Edit Model Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingModel ? "Edit Registered Model" : "Register New Model"}
        description="Provide the model identifier and environment variable name for credentials (never paste raw API keys)."
        footer={
          <>
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              form="ap-model-form"
              isLoading={
                createModelMutation.isPending || updateModelMutation.isPending
              }
            >
              {editingModel ? "Save Changes" : "Register Model"}
            </Button>
          </>
        }
      >
        <form id="ap-model-form" className="space-y-4" onSubmit={handleSaveModel}>
          {formError && <ErrorAlert title="Model validation" message={formError} />}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted">Slug Name</label>
              <input
                required
                disabled={Boolean(editingModel)}
                value={formState.name}
                onChange={(e) =>
                  setFormState((s) => ({ ...s, name: e.target.value }))
                }
                placeholder="llama-3.1-8b"
                className="w-full rounded-control border border-border bg-canvas px-3 py-2 font-mono text-xs text-foreground disabled:opacity-50"
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted">
                Display Name
              </label>
              <input
                required
                value={formState.display_name}
                onChange={(e) =>
                  setFormState((s) => ({ ...s, display_name: e.target.value }))
                }
                placeholder="Llama 3.1 8B Instruct"
                className="w-full rounded-control border border-border bg-canvas px-3 py-2 text-xs text-foreground"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted">Provider</label>
              <select
                value={formState.provider}
                onChange={(e) =>
                  setFormState((s) => ({
                    ...s,
                    provider: e.target.value as ModelProvider,
                  }))
                }
                className="w-full rounded-control border border-border bg-canvas px-3 py-2 text-xs text-foreground"
              >
                {PROVIDERS.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted">
                Model Identifier
              </label>
              <input
                required
                value={formState.model_identifier}
                onChange={(e) =>
                  setFormState((s) => ({
                    ...s,
                    model_identifier: e.target.value,
                  }))
                }
                placeholder="meta-llama/Llama-3.1-8B-Instruct"
                className="w-full rounded-control border border-border bg-canvas px-3 py-2 font-mono text-xs text-foreground"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted">
                API Key Env Var Name
              </label>
              <input
                value={formState.api_key_env_var}
                onChange={(e) =>
                  setFormState((s) => ({
                    ...s,
                    api_key_env_var: e.target.value,
                  }))
                }
                placeholder="HF_TOKEN"
                className="w-full rounded-control border border-border bg-canvas px-3 py-2 font-mono text-xs text-foreground"
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted">
                Version / Checkpoint
              </label>
              <input
                value={formState.version_checkpoint}
                onChange={(e) =>
                  setFormState((s) => ({
                    ...s,
                    version_checkpoint: e.target.value,
                  }))
                }
                placeholder="v1.0"
                className="w-full rounded-control border border-border bg-canvas px-3 py-2 font-mono text-xs text-foreground"
              />
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium text-muted">
              Base URL (optional)
            </label>
            <input
              value={formState.base_url}
              onChange={(e) =>
                setFormState((s) => ({ ...s, base_url: e.target.value }))
              }
              placeholder="http://localhost:11434/v1"
              className="w-full rounded-control border border-border bg-canvas px-3 py-2 font-mono text-xs text-foreground"
            />
          </div>

          <label className="inline-flex items-center gap-2 text-xs text-foreground">
            <input
              type="checkbox"
              checked={formState.is_active}
              onChange={(e) =>
                setFormState((s) => ({ ...s, is_active: e.target.checked }))
              }
              className="rounded border-border bg-canvas"
            />
            Active in registry
          </label>
        </form>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete Model"
        description={`Remove "${deleteTarget?.display_name ?? ""}" from the registry? Models referenced by existing experiments cannot be deleted.`}
        footer={
          <>
            <Button variant="secondary" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              isLoading={deleteModelMutation.isPending}
              onClick={async () => {
                if (!deleteTarget) return;
                await deleteModelMutation.mutateAsync(deleteTarget.id);
                setDeleteTarget(null);
              }}
            >
              Delete
            </Button>
          </>
        }
      >
        <p className="text-xs text-muted">
          Model slug:{" "}
          <span className="font-mono text-foreground">{deleteTarget?.name}</span>
        </p>
      </Modal>
    </AppShell>
  );
}

export default ModelTestingPage;
