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

## Implemented Endpoints (Phases 3–4)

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

## Planned Endpoint Modules (Phase 5+)

- `/benchmarks`
- `/red-team`
- `/comparisons`
- `/reports`
