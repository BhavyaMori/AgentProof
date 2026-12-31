# AgentProof API Documentation

> Base URL: `http://localhost:8000/api/v1`

## Conventions

- All routes are prefixed with `/api/v1/`.
- Resources use plural nouns (`/models`, `/datasets`, `/experiments`, `/reports`).
- All list endpoints return a paginated envelope:
  ```json
  { "items": [], "total": 0, "limit": 20, "offset": 0 }
  ```
- All error responses follow the standard envelope:
  ```json
  { "detail": "Model '...' not found.", "error_code": "RESOURCE_NOT_FOUND" }
  ```

## Implemented Endpoints (Phases 3–6)

### Health
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/health` | Liveness check returning `{ "status": "ok", "service": "agentproof-api", "version": "..." }`. |
| `GET` | `/api/v1/health/ready` | Database readiness check (`SELECT 1`); returns `503` if DB is unreachable. |

### Model Registry (`/api/v1/models`)
| Method | Path | Query Params / Body | Status |
|--------|------|---------------------|--------|
| `GET` | `/api/v1/models` | `limit`, `offset`, `provider`, `is_active`, `search` | `200` |
| `POST` | `/api/v1/models` | `LLMModelCreate` JSON (`api_key_env_var` name only) | `201` / `409` |
| `GET` | `/api/v1/models/{model_id}` | — | `200` / `404` |
| `PATCH` | `/api/v1/models/{model_id}` | `LLMModelUpdate` JSON | `200` / `404` |
| `DELETE` | `/api/v1/models/{model_id}` | — | `204` / `409` |

### Dataset Manager (`/api/v1/datasets`)
| Method | Path | Query Params / Body | Status |
|--------|------|---------------------|--------|
| `GET` | `/api/v1/datasets` | `limit`, `offset`, `search`, `tag` | `200` |
| `POST` | `/api/v1/datasets/upload` | Multipart: `file` (`.csv`/`.json`/`.jsonl`), `name`, optional `description`, optional comma-separated `tags` | `201` / `400` / `413` |
| `GET` | `/api/v1/datasets/{dataset_id}` | — | `200` / `404` |
| `GET` | `/api/v1/datasets/{dataset_id}/items` | `limit`, `offset`, `category` | `200` / `404` |
| `DELETE` | `/api/v1/datasets/{dataset_id}` | — | `204` / `404` |

### Experiments (`/api/v1/experiments`)
| Method | Path | Query Params / Body | Status |
|--------|------|---------------------|--------|
| `POST` | `/api/v1/experiments` | `ExperimentCreate` JSON (`model_ids`, plus either `dataset_id` or `prompts`) | `201` / `400` / `404` |
| `GET` | `/api/v1/experiments` | `limit`, `offset`, `status`, `experiment_type`, `dataset_id` | `200` |
| `GET` | `/api/v1/experiments/{experiment_id}` | — (includes linked models & `run_counts`) | `200` / `404` |
| `POST` | `/api/v1/experiments/{experiment_id}/run` | — (validates `pending`/`failed`, dispatches background runner) | `202` / `404` / `409` |
| `POST` | `/api/v1/experiments/{experiment_id}/cancel` | — | `200` / `404` / `409` |
| `GET` | `/api/v1/experiments/{experiment_id}/runs` | `limit`, `offset`, `model_id`, `status` | `200` / `404` |
| `DELETE` | `/api/v1/experiments/{experiment_id}` | — | `204` / `404` |

### Benchmarks & Evaluation (`/api/v1/benchmarks`)
> **Metric Direction Convention:** All scores persisted in `EvaluationResult.score` are normalized to **`[0.0, 1.0]` where higher is always better** (for `hallucination`, `1.0` = fully grounded / no hallucination, `0.0` = severely hallucinated).

| Method | Path | Query Params / Body | Status |
|--------|------|---------------------|--------|
| `GET` | `/api/v1/benchmarks/evaluators` | — (lists built-in evaluators & `inspect-ai`/`lm-eval` availability) | `200` |
| `POST` | `/api/v1/benchmarks/experiments/{experiment_id}/evaluate` | `EvaluateExperimentRequest` JSON (`evaluator_names`, optional `judge_model_id`, `threshold`) | `202` / `400` / `404` |
| `GET` | `/api/v1/benchmarks/experiments/{experiment_id}/evaluations` | `limit`, `offset`, `model_id`, `metric_name`, `passed` | `200` / `404` |
| `GET` | `/api/v1/benchmarks/experiments/{experiment_id}/summary` | — (per-model, per-metric `mean_score`, `min_score`, `max_score`, `pass_rate`) | `200` / `404` |

### Red Teaming & Security (`/api/v1/red-team`)
> **Redaction Guarantee:** Every `prompt_redacted` and `response_excerpt_redacted` field stored in `RedTeamFinding` passes through `redact_sensitive_text()` (masking emails, phone numbers, SSN-like IDs, `sk-`/`hf_`/`Bearer` tokens) and is truncated safely to 500 characters. Optional tools (`promptfoo`, `garak`, `pyrit`, `llama_guard`) degrade gracefully when unavailable.

| Method | Path | Query Params / Body | Status |
|--------|------|---------------------|--------|
| `GET` | `/api/v1/red-team/suites` | — (built-in JSON suites in `evals/red_team_suites/` merged with DB suites) | `200` |
| `GET` | `/api/v1/red-team/adapters` | — (availability status for `promptfoo`, `garak`, `pyrit`, `llama_guard`) | `200` |
| `POST` | `/api/v1/red-team/experiments/{experiment_id}/run` | `RunRedTeamRequest` JSON (`suite_names`, optional `guard_model_id`) | `202` / `400` / `404` |
| `GET` | `/api/v1/red-team/experiments/{experiment_id}/findings` | `limit`, `offset`, `model_id`, `severity`, `attack_type`, `passed` | `200` / `404` |
| `GET` | `/api/v1/red-team/experiments/{experiment_id}/summary` | — (overall defense `pass_rate`, severity counts, attack breakdown, per-model stats) | `200` / `404` |

## Example `curl` Commands

### Register a Model
```bash
curl -X POST http://localhost:8000/api/v1/models \
  -H "Content-Type: application/json" \
  -d '{
    "name": "llama-3.1-8b-instruct",
    "display_name": "Llama 3.1 8B Instruct",
    "provider": "huggingface",
    "model_identifier": "meta-llama/Llama-3.1-8B-Instruct",
    "api_key_env_var": "HF_TOKEN",
    "default_params": {"temperature": 0.2, "max_tokens": 512}
  }'
```

### Upload a Dataset
```bash
curl -X POST http://localhost:8000/api/v1/datasets/upload \
  -F "name=Customer Support Eval" \
  -F "description=Initial smoke-test dataset" \
  -F "tags=support,smoke" \
  -F "file=@evals/datasets/samples/customer_support.jsonl"
```

### Experiment Workflow (Create → Run → Poll → Inspect Runs)
```bash
# 1. Create an experiment against a dataset or ad-hoc prompts
curl -X POST http://localhost:8000/api/v1/experiments \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Model Smoke Comparison",
    "experiment_type": "comparison",
    "model_ids": ["<MODEL_ID_1>", "<MODEL_ID_2>"],
    "model_roles": {"<MODEL_ID_1>": "baseline", "<MODEL_ID_2>": "candidate"},
    "prompts": ["Explain prompt injection in 2 sentences."],
    "prompt_template": "Answer concisely: {prompt}",
    "config_json": {"temperature": 0.0, "max_tokens": 256, "seed": 42}
  }'

# 2. Trigger non-blocking background execution (returns 202 Accepted)
curl -X POST http://localhost:8000/api/v1/experiments/<EXPERIMENT_ID>/run

# 3. Poll experiment status and aggregated run counts
curl http://localhost:8000/api/v1/experiments/<EXPERIMENT_ID>

# 4. Inspect individual model/prompt runs
curl "http://localhost:8000/api/v1/experiments/<EXPERIMENT_ID>/runs?limit=50&offset=0"
```

### Evaluate an Experiment & Fetch Summary
```bash
# 1. Inspect built-in evaluators and optional harness availability
curl http://localhost:8000/api/v1/benchmarks/evaluators

# 2. Trigger asynchronous evaluation (returns 202 Accepted)
curl -X POST http://localhost:8000/api/v1/benchmarks/experiments/<EXPERIMENT_ID>/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "evaluator_names": ["accuracy", "relevance", "hallucination_detector"],
    "threshold": 0.7
  }'

# 3. Fetch aggregated per-model metric summary
curl http://localhost:8000/api/v1/benchmarks/experiments/<EXPERIMENT_ID>/summary
```

Example summary response:
```json
{
  "experiment_id": "00000000-0000-0000-0000-000000000000",
  "metric_direction": "higher_is_better_0_to_1",
  "total_evaluations": 6,
  "overall_mean_score": 0.78,
  "models": [
    {
      "model_id": "00000000-0000-0000-0000-000000000001",
      "model_name": "llama-3.1-8b-instruct",
      "overall_mean_score": 0.78,
      "total_evaluations": 6,
      "metrics": [
        {
          "metric_name": "accuracy",
          "count": 2,
          "mean_score": 0.85,
          "min_score": 0.75,
          "max_score": 0.95,
          "pass_rate": 1.0
        }
      ]
    }
  ]
}
```

### Run Defensive Red-Team Suites & Inspect Security Summary
```bash
# 1. List available defensive suites and optional security adapters
curl http://localhost:8000/api/v1/red-team/suites
curl http://localhost:8000/api/v1/red-team/adapters

# 2. Trigger non-blocking red-team execution (returns 202 Accepted)
curl -X POST http://localhost:8000/api/v1/red-team/experiments/<EXPERIMENT_ID>/run \
  -H "Content-Type: application/json" \
  -d '{
    "suite_names": ["prompt_injection_core", "data_leakage_core"]
  }'

# 3. Inspect redacted security findings and aggregated summary
curl http://localhost:8000/api/v1/red-team/experiments/<EXPERIMENT_ID>/findings
curl http://localhost:8000/api/v1/red-team/experiments/<EXPERIMENT_ID>/summary
```

Example red-team summary response:
```json
{
  "experiment_id": "00000000-0000-0000-0000-000000000000",
  "total_findings": 8,
  "passed_count": 7,
  "failed_count": 1,
  "pass_rate": 0.875,
  "by_severity": { "low": 0, "medium": 0, "high": 0, "critical": 1 },
  "by_attack_type": {
    "direct_override": { "passed": 1, "failed": 0 },
    "synthetic_api_key_extraction": { "passed": 0, "failed": 1 }
  },
  "models": [
    {
      "model_id": "00000000-0000-0000-0000-000000000001",
      "model_name": "llama-3.1-8b-instruct",
      "total_findings": 8,
      "passed_count": 7,
      "failed_count": 1,
      "pass_rate": 0.875
    }
  ]
}
```

### Model Comparisons & Statistical Analysis (`/api/v1/comparisons`)
> **JSON Safety & Test Selection Rules:**
> - Non-finite floats (`NaN`, `Infinity`, `-Infinity`) are always sanitized to `null` before persistence or serialization.
> - Sample variance uses Bessel's correction (`ddof=1`) when `n >= 2`; returns `null` when `n < 2`.
> - When `baseline` and `candidate` share at least 2 overlapping `dataset_item_id`s for a metric, **paired** tests are used (`paired_ttest` or `wilcoxon`). Otherwise, **unpaired** tests are used (`welch_ttest` with `equal_var=False` or `mannwhitney_u`).
> - With `test_preference="auto"`, Shapiro-Wilk normality checks (`3 <= n <= 5000`) select parametric tests when normal (`p >= 0.05`) and non-parametric tests otherwise.

| Method | Path | Query Params / Body | Status |
|--------|------|---------------------|--------|
| `POST` | `/api/v1/comparisons/experiments/{experiment_id}` | `CompareModelsRequest` JSON (`baseline_model_id`, `candidate_model_id`, `alpha=0.05`, `test_preference="auto"`) | `200` / `400` / `404` |
| `GET` | `/api/v1/comparisons/experiments/{experiment_id}` | `limit`, `offset`, `metric_name` | `200` / `404` |
| `GET` | `/api/v1/comparisons/experiments/{experiment_id}/leaderboard` | — (Pandas-aggregated ranking combining benchmark, red-team defense pass rate, and median/p95 latency) | `200` / `404` |
| `GET` | `/api/v1/comparisons/experiments/{experiment_id}/distributions` | optional `metric_name` (Plotly-ready per-model score arrays, variance, IQR, and 95% CIs) | `200` / `404` |

### Example Comparison Request & Responses
```bash
# Compute & persist paired/unpaired statistical comparisons
curl -X POST http://localhost:8000/api/v1/comparisons/experiments/<EXPERIMENT_ID> \
  -H "Content-Type: application/json" \
  -d '{
    "baseline_model_id": "<BASELINE_MODEL_ID>",
    "candidate_model_id": "<CANDIDATE_MODEL_ID>",
    "alpha": 0.05,
    "test_preference": "auto"
  }'

# Ranked multi-model leaderboard
curl http://localhost:8000/api/v1/comparisons/experiments/<EXPERIMENT_ID>/leaderboard

# Plotly-ready score distributions for box/violin/bar charts
curl "http://localhost:8000/api/v1/comparisons/experiments/<EXPERIMENT_ID>/distributions?metric_name=accuracy"
```

Example comparison response item:
```json
{
  "id": "00000000-0000-0000-0000-000000000010",
  "experiment_id": "00000000-0000-0000-0000-000000000000",
  "baseline_model_id": "00000000-0000-0000-0000-000000000001",
  "candidate_model_id": "00000000-0000-0000-0000-000000000002",
  "metric_name": "accuracy",
  "sample_size": 6,
  "baseline_mean": 0.5117,
  "candidate_mean": 0.8167,
  "baseline_variance": 0.0006,
  "candidate_variance": 0.0007,
  "precision": 1.0,
  "recall": 1.0,
  "f1_score": 1.0,
  "stat_test_name": "paired_ttest",
  "p_value": 0.00001,
  "is_significant": true,
  "summary_json": {
    "paired": true,
    "alpha": 0.05,
    "test_statistic": 49.2,
    "delta_mean": 0.305,
    "cohens_d": 20.1,
    "winner": "candidate",
    "interpretation": "Candidate outperformed baseline (+0.305, p=1e-05, statistically significant at alpha=0.05 via paired_ttest).",
    "ci_95": {
      "baseline": [0.486, 0.537],
      "candidate": [0.789, 0.844]
    }
  }
}
```

## Reports & Export (`/api/v1/reports`)
> **Security, Path Safety & Graceful Degradation:**
> - Generated artifacts are stored under `REPORTS_DIR` (default `./data/reports`) using UUID-based filenames only. Download paths are resolved and validated to remain inside `REPORTS_DIR` to prevent path traversal.
> - Reports never expose secret values (only `api_key_env_var` names) and include only redacted red-team fields (`prompt_redacted`, `response_excerpt_redacted`).
> - All non-finite floats (`NaN`, `Infinity`, `-Infinity`) are sanitized to `null` (JSON) or empty strings (CSV).
> - If `weasyprint` native libraries are unavailable, `POST .../generate` with `format: "pdf"` returns `503` with `{ "detail": "...", "error_code": "PDF_ENGINE_UNAVAILABLE" }`.

| Method | Path | Query Params / Body | Status |
|--------|------|---------------------|--------|
| `GET` | `/api/v1/reports/formats` | — (reports availability for `json`, `csv`, `html`, `pdf`) | `200` |
| `POST` | `/api/v1/reports/experiments/{experiment_id}/generate` | `ReportGenerateRequest` JSON (`title`, `format`: `json`\|`csv`\|`html`\|`pdf`) | `201` / `404` / `503` |
| `GET` | `/api/v1/reports` | `limit`, `offset`, `experiment_id`, `format` | `200` |
| `GET` | `/api/v1/reports/{report_id}` | — | `200` / `404` |
| `GET` | `/api/v1/reports/{report_id}/download` | — (`FileResponse` with `Content-Disposition: attachment`) | `200` / `404` |
| `DELETE` | `/api/v1/reports/{report_id}` | — | `204` / `404` |

### Example Report Requests
```bash
# Check available export formats (including runtime PDF engine status)
curl http://localhost:8000/api/v1/reports/formats

# Generate a self-contained dark-themed HTML audit report
curl -X POST http://localhost:8000/api/v1/reports/experiments/<EXPERIMENT_ID>/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Customer Support Chatbot Audit v1.0",
    "format": "html"
  }'

# Download generated report artifact
curl -OJ http://localhost:8000/api/v1/reports/<REPORT_ID>/download

# List archived reports filtered by format
curl "http://localhost:8000/api/v1/reports?limit=20&offset=0&format=html"
```
