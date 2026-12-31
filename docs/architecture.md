# AgentProof Architecture

AgentProof is a layered AI reliability, evaluation, statistical comparison, and red-teaming platform designed for deterministic reproducibility, graceful degradation of optional tooling, and strict security isolation.

---

## 1. Layered System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React 18 + TypeScript + Vite)"]
        UI["7 Console Pages<br/>(Evaluation, Testing, Benchmarks,<br/>Red Teaming, Comparison, Datasets, Reports)"]
        Hooks["TanStack Query Hooks"]
        ApiClient["Typed HTTP Client<br/>(frontend/src/services/api.ts)"]
        UI --> Hooks --> ApiClient
    end

    subgraph Edge["Production Reverse Proxy"]
        Nginx["Nginx (SPA fallback + /api -> backend:8000)"]
    end

    subgraph Backend["FastAPI Backend (backend/app/)"]
        Endpoints["api/v1/endpoints/<br/>(HTTP routing & validation only)"]
        Schemas["schemas/<br/>(Pydantic v2 DTOs)"]
        Services["services/<br/>(domain logic)"]
        Workers["workers/<br/>(async execution runners)"]
        Models["models/<br/>(SQLAlchemy 2.x ORM)"]
        Core["core/<br/>(config, DB session, logging, exceptions)"]
        Endpoints --> Schemas
        Endpoints --> Services
        Endpoints --> Workers
        Services --> Models
        Workers --> Models
        Endpoints --> Core
    end

    subgraph Storage["Persistence & Artifacts"]
        PG[("PostgreSQL 16<br/>(Alembic migrations)")]
        FS["Local Volumes<br/>./data/uploads | ./data/reports<br/>./evals/red_team_suites"]
    end

    ApiClient --> Nginx --> Endpoints
    Models --> PG
    Services --> FS
```

### Layer Responsibilities
- **`api/v1/endpoints/`**: HTTP routing, query/body validation, status codes, and delegating to services. Zero raw SQL or domain logic.
- **`services/`**: Pure domain logic organized by capability:
  - `llm_providers/` — Provider-agnostic `BaseLLMProvider` interface (`huggingface`, `openai_compatible`, `mock`).
  - `evaluation/` & `hallucination/` — Rubric evaluators, `LLMJudgeEvaluator`, `HallucinationDetector`, and optional `inspect-ai` / `lm-evaluation-harness` adapters.
  - `red_teaming/` & `guardrails/` — Suite loader, response analyzers, redaction pipeline, `LlamaGuardClassifier`, and optional `promptfoo` / `garak` / PyRIT adapters.
  - `statistics/` — Descriptive stats, paired/unpaired significance tests, Cohen's `d`, classification metrics, and Pandas leaderboard builder.
  - `reporting/` — Reproducible payload builder and `JSON`/`CSV`/`HTML`/`PDF` renderers with `ReportService`.
- **`models/`**: Typed SQLAlchemy 2.x ORM entities shared across PostgreSQL (production) and in-memory SQLite (automated tests).
- **`schemas/`**: Pydantic v2 DTOs enforcing strict input validation and uniform `{ detail, error_code }` error envelopes.
- **`core/`**: `pydantic-settings` configuration, async DB session lifecycle, structured logging, and `AppError` hierarchy.

---

## 2. Asynchronous Job Execution Flow

Long-running operations (model execution, benchmark evaluation, and red-team suites) never block HTTP request handlers:

```mermaid
sequenceDiagram
    participant UI as React Console
    participant API as FastAPI Endpoint
    participant BG as BackgroundTasks / Worker
    participant DB as PostgreSQL
    participant LLM as LLM Provider Adapter

    UI->>API: POST /api/v1/experiments/{id}/run
    API->>DB: Verify status in (pending, failed)
    API->>BG: Queue run_experiment(experiment_id)
    API-->>UI: 202 Accepted

    BG->>DB: Transition Experiment -> running
    loop Bounded concurrency (Semaphore)
        BG->>LLM: generate(prompt, params)
        LLM-->>BG: text, latency_ms, token counts
        BG->>DB: Persist ExperimentRun (completed/failed)
    end
    BG->>DB: Transition Experiment -> completed

    UI->>API: Poll GET /api/v1/experiments/{id}
    API-->>UI: status=completed, run_counts
```

---

## 3. Provider Abstraction & Graceful Degradation

All LLM calls flow through `services/llm_providers/base.py` (`BaseLLMProvider`), making Hugging Face, OpenAI-compatible endpoints, Ollama, vLLM, and deterministic `MockLLMProvider` fully interchangeable.

Optional external dependencies degrade cleanly instead of crashing the API:
- **Evaluation harnesses (`inspect-ai`, `lm-eval`)**: Reported as unavailable with explanatory reasons via `GET /api/v1/benchmarks/evaluators`.
- **Red-team tools (`promptfoo`, `garak`, `pyrit`, `llama_guard`)**: Reported via `GET /api/v1/red-team/adapters` with automatic fallback to internal offline suites.
- **PDF export (`weasyprint`)**: Checked at runtime via `is_pdf_engine_available()`. If native Cairo/Pango libraries are absent, `POST /api/v1/reports/experiments/{id}/generate` with `format="pdf"` returns HTTP `503` with `error_code: "PDF_ENGINE_UNAVAILABLE"` recommending `html` (print-ready) or `json` export.

---

## 4. Security & Redaction Boundaries

1. **No Raw Secrets:** `LLMModel` stores only `api_key_env_var` names — never API keys or credentials. Reports inherit this guarantee.
2. **Automatic Redaction:** Red-team findings persist only `prompt_redacted` and `response_excerpt_redacted` after passing through `redact_sensitive_text()` (masking emails, phone numbers, SSNs, and API tokens) and truncating safely.
3. **XSS Prevention:** All dynamic text interpolated into exported HTML reports is escaped via `html.escape(..., quote=True)`.
4. **Path Traversal Protection:** Uploaded datasets and generated reports use UUID-based filenames only. `ReportService.resolve_safe_path()` verifies every resolved download path stays strictly within `settings.reports_dir` (`Path.is_relative_to`).
5. **Non-Finite Float Sanitization:** Statistics and report exporters convert `NaN`, `Infinity`, and `-Infinity` to `None`/`null` (or empty string in CSV).
6. **Non-Root Container Execution:** The backend production Docker image runs under an unprivileged `appuser` account.

---

## 5. Data Model (Entity-Relationship Diagram)

```mermaid
erDiagram
    LLM_MODELS ||--o{ EXPERIMENT_MODELS : participates_in
    EXPERIMENTS ||--o{ EXPERIMENT_MODELS : links
    DATASETS ||--o{ DATASET_ITEMS : contains
    DATASETS ||--o{ EXPERIMENTS : evaluates
    EXPERIMENTS ||--o{ EXPERIMENT_RUNS : executes
    LLM_MODELS ||--o{ EXPERIMENT_RUNS : generates
    DATASET_ITEMS ||--o{ EXPERIMENT_RUNS : prompts
    EXPERIMENT_RUNS ||--o{ EVALUATION_RESULTS : scored_by
    EXPERIMENTS ||--o{ RED_TEAM_FINDINGS : audits
    LLM_MODELS ||--o{ RED_TEAM_FINDINGS : tested_for
    RED_TEAM_SUITES ||--o{ RED_TEAM_FINDINGS : defines
    EXPERIMENTS ||--o{ COMPARISON_RESULTS : compares
    EXPERIMENTS ||--o{ REPORTS : exports
```
