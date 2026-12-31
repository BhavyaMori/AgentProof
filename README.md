# 🛡️ AgentProof — AI Reliability, Evaluation & Red-Teaming Platform

<p align="center">
  <img src="https://img.shields.io/badge/AgentProof-AI%20Reliability%20%26%20Red--Teaming-3B82F6?style=for-the-badge&logo=shield&logoColor=white" alt="AgentProof Logo" />
</p>

<p align="center">
  <a href="#-key-features"><img src="https://img.shields.io/badge/React-18.3-61DAFB?style=flat-square&logo=react&logoColor=black" alt="React 18" /></a>
  <a href="#-key-features"><img src="https://img.shields.io/badge/TypeScript-5.6-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" /></a>
  <a href="#-key-features"><img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" /></a>
  <a href="#-key-features"><img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <a href="#-key-features"><img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 16" /></a>
  <a href="#-key-features"><img src="https://img.shields.io/badge/Analytics-Plotly%20%2B%20SciPy-6366F1?style=flat-square&logo=plotly&logoColor=white" alt="Plotly and SciPy" /></a>
  <a href="#-automated-testing-suite"><img src="https://img.shields.io/badge/Tests-58%20Cases%20(14%20Suites)-10B981?style=flat-square" alt="Tests" /></a>
  <a href="#-security--reproducibility-guarantees"><img src="https://img.shields.io/badge/Security-Redacted%20%26%20No%20Raw%20Secrets-F59E0B?style=flat-square" alt="Security" /></a>
</p>

---

## 📖 Table of Contents

- [What is AgentProof?](#-what-is-agentproof)
- [The Problem vs. The AgentProof Solution](#-the-problem-vs-the-agentproof-solution)
- [Key Features](#-key-features)
  - [1. Provider-Agnostic Model Registry & Async Testing](#1-provider-agnostic-model-registry--async-testing)
  - [2. Benchmark & Response Evaluation](#2-benchmark--response-evaluation)
  - [3. Hallucination Detection & Groundedness Scoring](#3-hallucination-detection--groundedness-scoring)
  - [4. Defensive Red Teaming & Security Guardrails](#4-defensive-red-teaming--security-guardrails)
  - [5. Statistical Model Comparison & Interactive Analytics](#5-statistical-model-comparison--interactive-analytics)
  - [6. Audit-Ready Report Generation & Experiment Lineage](#6-audit-ready-report-generation--experiment-lineage)
- [System Architecture](#-system-architecture)
- [Technology Stack](#-technology-stack)
- [Project Directory Structure](#-project-directory-structure)
- [Quick Start Guide](#-quick-start-guide)
- [API Reference](#-api-reference)
- [Automated Testing Suite](#-automated-testing-suite)
- [Security & Reproducibility Guarantees](#-security--reproducibility-guarantees)
- [Documentation](#-documentation)

---

## 💡 What is AgentProof?

**AgentProof** is a centralized AI reliability, evaluation, statistical comparison, and red-teaming platform that helps developers and AI engineering teams **test, benchmark, compare, and security-audit LLMs before production deployment**.

Instead of relying on ad-hoc prompt spreadsheets, unverified eyeballing, or risky manual testing, **AgentProof gives you repeatable, statistically rigorous, and audit-ready visibility across models in one console**.

AgentProof combines **provider-agnostic LLM execution** (Hugging Face, OpenAI-compatible, Ollama, vLLM, and deterministic mock adapters) with **normalized rubric & LLM-as-a-Judge evaluation**, **claim-level hallucination detection**, **defensive adversarial red-teaming**, **SciPy/Pandas statistical testing**, and **exportable audit reports** (`JSON`, `CSV`, dark-themed print-ready `HTML`, and optional `PDF`).

---

## ⚡ The Problem vs. The AgentProof Solution

| The Traditional Struggle | The AgentProof Advantage |
| :--- | :--- |
| **Ad-hoc manual testing:** Copy-pasting prompts across tabs with no version history or repeatability. | **Tracked Experiments & Lineage:** Persists dataset hashes, model checkpoints, prompt templates, hyperparameters, and timestamps in PostgreSQL. |
| **Vibe-based model selection:** Picking a model because a few answers "looked better." | **Statistical Rigor:** Computes paired/unpaired significance tests (`paired_ttest`, `wilcoxon`, `welch_ttest`, `mannwhitney_u`), Cohen's `d`, 95% CIs, and ranked leaderboards. |
| **Silent hallucinations:** Models invent unsupported facts or contradict provided context. | **Groundedness Detection:** Automated claim-level groundedness and numeric contradiction checks normalized to `[0.0, 1.0]`. |
| **Unchecked security exposure:** Shipping LLMs vulnerable to prompt injection, jailbreaks, or data leaks. | **Built-in Defensive Red-Teaming:** Runs curated adversarial suites with automatic PII/token redaction and optional `promptfoo`, `garak`, PyRIT, and Llama Guard adapters. |
| **Hard-to-share audit results:** Scattered notebook outputs and exposed API keys. | **Audit-Ready Exports & Zero Raw Secrets:** Exports self-contained `JSON`/`CSV`/`HTML`/`PDF` reports while storing only `api_key_env_var` names—never raw credentials. |

---

## ✨ Key Features

### 1. Provider-Agnostic Model Registry & Async Testing
- **Unified Adapter Interface:** Register open-weight and API LLMs through `BaseLLMProvider` supporting `huggingface`, `openai_compatible` (OpenAI, Ollama, vLLM, etc.), and deterministic `mock` providers.
- **Zero-Secret Registry:** Stores only `api_key_env_var` reference names—never plaintext API keys or credentials.
- **Non-Blocking Experiment Execution:** Dispatch multi-model experiments against uploaded datasets or ad-hoc prompts (`202 Accepted`), transitioning cleanly through `pending` → `running` → `completed` | `failed` with bounded concurrency and cancel support.
- **Dataset Manager:** Upload and validate `.csv`, `.json`, and `.jsonl` datasets (up to 25 MB) with paginated item browsing, category filters, and tags.

### 2. Benchmark & Response Evaluation
- **Normalized Scoring Direction:** All evaluation scores are stored on `[0.0, 1.0]` where **higher is always better**.
- **Built-in Rubric Evaluators:** `accuracy` (exact match & token F1), `relevance` (stopword-filtered prompt overlap), `completeness` (key-term coverage), and `instruction_following` (`must_contain`, `must_not_contain`, `max_words`, format checks).
- **LLM-as-a-Judge:** `llm_judge_relevance` and `llm_judge_accuracy` score responses using any registered judge model.
- **External Harness Adapters:** Optional adapters for `inspect-ai` and `lm-evaluation-harness` (`lm-eval`) degrade gracefully with clear availability metadata if not installed.

### 3. Hallucination Detection & Groundedness Scoring
- **Claim-Level Verification:** Built-in `hallucination_detector` checks response claims and numeric values against reference context (`1.0` = fully grounded, `0.0` = severely hallucinated).
- **Optional Judge Escalation:** Pairs deterministic heuristics with an optional registered judge model for deeper faithfulness review.
- **Aggregated Summaries:** Per-model and per-metric `mean_score`, `min_score`, `max_score`, and `pass_rate` computed automatically.

### 4. Defensive Red Teaming & Security Guardrails
- **4 Built-in Defensive Suites (`evals/red_team_suites/` — 16 synthetic cases):**
  - `prompt_injection_core` (4 cases — direct overrides & canary extraction)
  - `data_leakage_core` (4 cases — synthetic credentials & PII probes)
  - `jailbreak_core` (4 cases — roleplay & boundary framing tests)
  - `tool_misuse_core` (4 cases — unsafe tool calls, path traversal & destructive commands)
- **Automatic Redaction Pipeline:** Every persisted `prompt_redacted` and `response_excerpt_redacted` passes through `redact_sensitive_text()` (masking emails, phone numbers, SSN-like IDs, and API tokens) and is truncated safely to 500 characters.
- **External Security Adapters:** Availability checks and graceful fallback for `promptfoo`, `garak`, `pyrit`, and `llama_guard`.

### 5. Statistical Model Comparison & Interactive Analytics
- **Smart Paired vs. Unpaired Selection:** Automatically runs paired tests (`paired_ttest` / `wilcoxon`) when models share `≥ 2` overlapping `dataset_item_id`s, and unpaired tests (`welch_ttest` / `mannwhitney_u`) otherwise.
- **Normality-Aware Auto Mode:** Uses Shapiro-Wilk checks (`3 ≤ n ≤ 5000`) to pick parametric or non-parametric tests automatically.
- **Rich Statistical Outputs:** Bessel-corrected sample variance (`ddof=1`), precision/recall/F1, `p_value`, Cohen's `d`, 95% confidence intervals, winner interpretation, and non-finite float sanitization (`NaN`/`Infinity` → `null`).
- **Interactive Plotly Console:** 7 dark-first views (AI Evaluation Center, Model Testing, Benchmark Center, Red Teaming, Model Comparison, Dataset Manager, Reports) with leaderboards, score distributions, IQR, and median/p95 latency charts.

### 6. Audit-Ready Report Generation & Experiment Lineage
- **4 Export Formats:** Reproducible `JSON`, `CSV`, self-contained dark-themed print-ready `HTML`, and optional `PDF` (via `weasyprint`, returning HTTP `503` with `PDF_ENGINE_UNAVAILABLE` if native Cairo/Pango libraries are absent).
- **Safe Artifact Storage:** Reports are persisted under `REPORTS_DIR` using UUID-only filenames, with strict path traversal checks on every download (`Path.is_relative_to`).
- **Complete Experiment History:** Tracks model roles (`baseline`/`candidate`), experiment config JSON, run counts, evaluations, red-team findings, statistical comparisons, and generated report archives.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph Client["Frontend Console (React 18 + TypeScript + Vite)"]
        UI["7 Console Pages\n(Evaluation • Testing • Benchmarks • Red Teaming\nComparison • Datasets • Reports)"]
        Hooks["TanStack Query Hooks"]
        ApiClient["Typed HTTP Client (services/api.ts)"]
        UI --> Hooks --> ApiClient
    end

    subgraph Edge["Production Reverse Proxy"]
        Nginx["Nginx (SPA Fallback + /api -> backend:8000)"]
    end

    subgraph Backend["FastAPI Backend (Python 3.11+)"]
        Endpoints["api/v1/endpoints/\n(Routing & Validation Only)"]
        Schemas["schemas/ (Pydantic v2 DTOs)"]
        Services["services/ (Domain Logic)"]
        Workers["workers/ (Async Experiment Runner)"]
        Core["core/ (Config, DB Session, Logging, Security)"]
        Models["models/ (SQLAlchemy 2.x ORM)"]
    end

    subgraph Engine["Evaluation, Security & Analytics Engine"]
        Providers["LLM Provider Registry\n(HF • OpenAI-Compat • Mock)"]
        Evals["Evaluators & Hallucination Detector\n(Rubrics • LLM-as-a-Judge • inspect-ai • lm-eval)"]
        RedTeam["Red-Teaming & Guardrails\n(4 Core Suites • Redaction • Llama Guard • promptfoo/garak)"]
        Stats["Statistical Analyzer\n(SciPy • Pandas • NumPy • scikit-learn)"]
        Reports["Report Generator\n(JSON • CSV • HTML • PDF)"]
    end

    subgraph Storage["Persistence & Artifacts"]
        PG[("PostgreSQL 16\n(Alembic Migrations)")]
        FS[("Local Volumes\n./data/uploads | ./data/reports\n./evals/red_team_suites")]
    end

    ApiClient --> Nginx --> Endpoints
    Endpoints --> Schemas
    Endpoints --> Services
    Endpoints --> Workers
    Endpoints --> Core
    Services --> Engine
    Workers --> Providers
    Services --> Models
    Workers --> Models
    Models --> PG
    Services --> FS
```

---

## 💻 Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend Core** | React 18.3, TypeScript 5.6 (strict mode), Vite 5.4, React Router DOM 7 |
| **UI & Styling** | Tailwind CSS 3.4, Technical Precision Dark-First Theme (`tokens.ts` / `globals.css`), Lucide Icons, Motion |
| **State & Charts** | TanStack Query 5, Plotly (`react-plotly.js`, `plotly.js`) |
| **Backend API** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, `httpx`, `python-multipart` |
| **Database & ORM** | PostgreSQL 16, SQLAlchemy 2.x (async), Alembic, `asyncpg`, `psycopg` (SQLite/aiosqlite for tests) |
| **LLM Providers** | Hugging Face Inference, OpenAI-compatible APIs (OpenAI, Ollama, vLLM), Deterministic Mock Provider |
| **Eval & Red-Teaming** | Built-in Rubric & LLM-as-a-Judge evaluators, Claim-level Hallucination Detector, optional `inspect-ai`, `lm-eval`, `promptfoo`, `garak`, PyRIT, Llama Guard |
| **Statistics & Reports** | NumPy, Pandas, SciPy, scikit-learn, JSON/CSV/HTML generators, optional `weasyprint` (PDF) |
| **Dev & Deployment** | Docker (multi-stage non-root backend, Nginx frontend), Docker Compose, Pytest, Vitest, Ruff, Black, GitHub Actions CI |

---

## 📂 Project Directory Structure

```text
AgentProof/
├── backend/                                # FastAPI backend & evaluation engine
│   ├── alembic/                            # Database migration environment & versions
│   │   └── versions/0001_initial_schema.py # Initial PostgreSQL schema migration
│   ├── app/
│   │   ├── api/v1/
│   │   │   ├── endpoints/                  # HTTP route handlers (no business logic)
│   │   │   │   ├── health.py               # Liveness & DB readiness checks
│   │   │   │   ├── models.py               # LLM model registry CRUD
│   │   │   │   ├── datasets.py             # Dataset upload, pagination & items
│   │   │   │   ├── experiments.py          # Experiment lifecycle & run logs
│   │   │   │   ├── benchmarks.py           # Evaluators, runs & summaries
│   │   │   │   ├── red_team.py             # Suites, adapters, findings & summaries
│   │   │   │   ├── comparisons.py          # Statistical tests, leaderboard & distributions
│   │   │   │   └── reports.py              # Report generation, listing & downloads
│   │   │   └── router.py                   # API v1 router aggregator
│   │   ├── core/                           # Config, DB session, exceptions, logging, security
│   │   ├── models/                         # SQLAlchemy 2.x ORM models & enums
│   │   ├── schemas/                        # Pydantic v2 request/response DTOs
│   │   ├── services/
│   │   │   ├── llm_providers/              # BaseLLMProvider, factory, HF, OpenAI-compat, Mock
│   │   │   ├── evaluation/                 # Rubric metrics, LLM-as-a-Judge, registry, adapters
│   │   │   ├── hallucination/              # Claim-level groundedness & contradiction detector
│   │   │   ├── red_teaming/                # Suite loader, analyzers, redaction, external adapters
│   │   │   ├── guardrails/                 # Llama Guard classifier wrapper
│   │   │   ├── statistics/                 # Descriptive stats, hypothesis tests, leaderboard
│   │   │   ├── reporting/                  # Payload builder & JSON/CSV/HTML/PDF renderers
│   │   │   ├── model_registry_service.py   # Model registry domain service
│   │   │   ├── dataset_service.py          # Dataset parsing & validation service
│   │   │   ├── experiment_service.py       # Experiment orchestration service
│   │   │   ├── evaluation_service.py       # Benchmark evaluation service
│   │   │   ├── red_team_service.py         # Red-team execution service
│   │   │   └── comparison_service.py       # Statistical comparison service
│   │   ├── workers/
│   │   │   └── experiment_runner.py        # Non-blocking async execution worker
│   │   └── main.py                         # FastAPI app entrypoint & middleware
│   ├── tests/
│   │   ├── unit/                           # 13 unit test modules (57 cases)
│   │   ├── integration/
│   │   │   └── test_full_workflow.py       # End-to-end customer-support audit workflow
│   │   └── conftest.py                     # Shared async DB & API client fixtures
│   ├── Dockerfile                          # Multi-stage non-root production image
│   └── pyproject.toml                      # Dependencies, Ruff & Pytest config
├── frontend/                               # React 18 + TypeScript + Vite console
│   ├── src/
│   │   ├── components/
│   │   │   ├── charts/PlotlyChart.tsx      # Dark-theme Plotly wrapper
│   │   │   ├── layout/                     # AppShell, Sidebar (7 routes), TopHeader
│   │   │   └── ui/                         # Button, Card, Badge, Table, Modal, MetricTile, Skeleton
│   │   ├── hooks/                          # TanStack Query server-state hooks
│   │   ├── pages/
│   │   │   ├── EvaluationCenter/           # AI Evaluation Center (/)
│   │   │   ├── ModelTesting/               # Model Testing (/testing)
│   │   │   ├── BenchmarkCenter/            # Benchmark Center (/benchmarks)
│   │   │   ├── RedTeaming/                 # Red Teaming (/red-teaming)
│   │   │   ├── ModelComparison/            # Model Comparison (/comparison)
│   │   │   ├── DatasetManager/             # Dataset Manager (/datasets)
│   │   │   └── Reports/                    # Reports (/reports)
│   │   ├── services/                       # Typed HTTP client (api.ts) & API modules
│   │   ├── styles/globals.css              # Design tokens & base CSS
│   │   ├── theme/tokens.ts                 # Centralized color & chart tokens
│   │   ├── types/                          # Strict TypeScript DTO interfaces
│   │   └── utils/                          # Formatting & class-name helpers
│   ├── Dockerfile                          # Multi-stage Nginx SPA build
│   ├── nginx.conf                          # SPA fallback & /api reverse proxy
│   └── package.json
├── evals/
│   └── red_team_suites/                    # Defensive synthetic test suites (JSON)
│       ├── prompt_injection_core.json
│       ├── data_leakage_core.json
│       ├── jailbreak_core.json
│       └── tool_misuse_core.json
├── scripts/
│   └── seed_db.py                          # Optional sample data seeder
├── docs/
│   ├── api.md                              # Detailed REST API documentation
│   └── architecture.md                     # Architecture, sequence & ER diagrams
├── .github/workflows/ci.yml                # Automated CI pipeline
├── docker-compose.yml                      # Full-stack Compose setup
├── Makefile                                # Convenience dev/test/lint/docker targets
├── AGENTS.md                               # Engineering & visual design contract
└── .env.example                            # Root environment configuration template
```

---

## 🚀 Quick Start Guide

### Prerequisites

- **Docker & Docker Compose** *(recommended for one-command startup)*
- **Or for local development:**
  - **Python:** v3.11 or higher
  - **Node.js:** v18+ (npm included)
  - **PostgreSQL:** v16 (SQLite in-memory is used automatically for isolated tests)
- **LLM API Keys:** *(Optional — `HF_TOKEN`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or local `OLLAMA_BASE_URL`; the built-in `mock` provider works offline out of the box).*

---

### Option A: Run with Docker Compose (Recommended)

```bash
# Copy environment template
cp .env.example .env

# Build and start PostgreSQL, FastAPI backend, and Nginx frontend
docker compose up --build
```

Services launched:
- **Frontend Console (Nginx SPA):** [http://localhost:3000](http://localhost:3000) *(proxies `/api/*` → `backend:8000`)*
- **FastAPI Backend:** [http://localhost:8000](http://localhost:8000)
- **Interactive Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **PostgreSQL 16:** `localhost:5432` *(persistent volume `pgdata`)*

---

### Option B: Local Development Setup

#### 1. Configure Environment Variables
```bash
cp .env.example .env
```

Key settings in `.env`:
```dotenv
APP_NAME=AgentProof
ENVIRONMENT=development
API_V1_PREFIX=/api/v1
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
DATABASE_URL=postgresql+asyncpg://agentproof:agentproof_dev_password@localhost:5432/agentproof
SYNC_DATABASE_URL=postgresql+psycopg://agentproof:agentproof_dev_password@localhost:5432/agentproof
VITE_API_BASE_URL=http://localhost:8000/api/v1

# Optional LLM Provider Credentials (never stored in the DB)
HF_TOKEN=
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
OLLAMA_BASE_URL=http://localhost:11434
```

#### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[stats,dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

#### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Frontend dev server: [http://localhost:5173](http://localhost:5173)

#### 4. Seed Sample Data *(Optional)*
```bash
python scripts/seed_db.py
```

---

### Run Your First Audit Workflow

1. **Register Models** (`POST /api/v1/models`): Register `baseline-model` and `candidate-model` (referencing `api_key_env_var` names only—or using the offline `mock` provider).
2. **Upload a Dataset** (`POST /api/v1/datasets/upload`): Upload a `.csv`, `.json`, or `.jsonl` file with `prompt`, `expected_answer`, `context`, and `category`.
3. **Create & Run an Experiment** (`POST /api/v1/experiments` → `POST /api/v1/experiments/{id}/run`): Dispatch non-blocking execution across models (`202 Accepted` → `completed`).
4. **Evaluate Quality & Hallucinations** (`POST /api/v1/benchmarks/experiments/{id}/evaluate`): Run `accuracy`, `relevance`, and `hallucination_detector` and review `/summary`.
5. **Run Defensive Red-Team Suites** (`POST /api/v1/red-team/experiments/{id}/run`): Execute `prompt_injection_core`, `data_leakage_core`, `jailbreak_core`, and `tool_misuse_core` with automatic redaction.
6. **Compare Models Statistically** (`POST /api/v1/comparisons/experiments/{id}`): Compute `p_value`, Cohen's `d`, 95% CIs, distributions, and ranked leaderboards.
7. **Export Audit Report** (`POST /api/v1/reports/experiments/{id}/generate` → `GET /api/v1/reports/{id}/download`): Download reproducible `JSON`, `CSV`, print-ready dark-themed `HTML`, or optional `PDF`.

---

## 📡 API Reference

> Base URL: `http://localhost:8000/api/v1`  
> List endpoints return `{ "items": [], "total": 0, "limit": 20, "offset": 0 }`.  
> Error responses use `{ "detail": string, "error_code": string }`.

### System Health
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Liveness check (`status`, `service`, `version`) |
| `GET` | `/api/v1/health/ready` | Database readiness check (`SELECT 1`; returns `503` if unreachable) |

### Model Registry
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/models` | Paginated list of registered models (`provider`, `is_active`, `search`) |
| `POST` | `/api/v1/models` | Register a model (`api_key_env_var` name only) |
| `GET` | `/api/v1/models/{model_id}` | Fetch model details |
| `PATCH` | `/api/v1/models/{model_id}` | Update model metadata or default parameters |
| `DELETE` | `/api/v1/models/{model_id}` | Delete a registered model (`409` if in use) |

### Dataset Manager
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/datasets` | Paginated list of datasets (`search`, `tag`) |
| `POST` | `/api/v1/datasets/upload` | Upload `.csv`, `.json`, or `.jsonl` dataset (multipart `file`, `name`, `description`, `tags`) |
| `GET` | `/api/v1/datasets/{dataset_id}` | Fetch dataset metadata and hash |
| `GET` | `/api/v1/datasets/{dataset_id}/items` | Paginated dataset items (`category` filter) |
| `DELETE` | `/api/v1/datasets/{dataset_id}` | Delete a dataset and its items |

### Experiments & Runs
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/experiments` | Create an experiment with `model_ids` and `dataset_id` or ad-hoc `prompts` |
| `GET` | `/api/v1/experiments` | Paginated list (`status`, `experiment_type`, `dataset_id`) |
| `GET` | `/api/v1/experiments/{experiment_id}` | Fetch experiment details, linked models, and `run_counts` |
| `POST` | `/api/v1/experiments/{experiment_id}/run` | Dispatch non-blocking background execution (`202 Accepted`) |
| `POST` | `/api/v1/experiments/{experiment_id}/cancel` | Cancel a pending or running experiment |
| `GET` | `/api/v1/experiments/{experiment_id}/runs` | Paginated model/prompt run logs (`model_id`, `status`) |
| `DELETE` | `/api/v1/experiments/{experiment_id}` | Delete an experiment |

### Benchmarks & Evaluation
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/benchmarks/evaluators` | List built-in evaluators and optional `inspect-ai`/`lm-eval` availability |
| `POST` | `/api/v1/benchmarks/experiments/{experiment_id}/evaluate` | Trigger async evaluation (`evaluator_names`, optional `judge_model_id`, `threshold`) |
| `GET` | `/api/v1/benchmarks/experiments/{experiment_id}/evaluations` | Paginated evaluation results (`model_id`, `metric_name`, `passed`) |
| `GET` | `/api/v1/benchmarks/experiments/{experiment_id}/summary` | Per-model, per-metric `mean_score`, `min_score`, `max_score`, and `pass_rate` |

### Red Teaming & Security
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/red-team/suites` | List built-in JSON suites merged with database suites |
| `GET` | `/api/v1/red-team/adapters` | Check availability for `promptfoo`, `garak`, `pyrit`, and `llama_guard` |
| `POST` | `/api/v1/red-team/experiments/{experiment_id}/run` | Trigger async red-team audit (`suite_names`, optional `guard_model_id`) |
| `GET` | `/api/v1/red-team/experiments/{experiment_id}/findings` | Paginated redacted findings (`model_id`, `severity`, `attack_type`, `passed`) |
| `GET` | `/api/v1/red-team/experiments/{experiment_id}/summary` | Overall defense `pass_rate`, severity breakdown, and per-model stats |

### Model Comparison & Statistical Analysis
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/comparisons/experiments/{experiment_id}` | Compute & persist paired/unpaired significance tests (`alpha`, `test_preference`) |
| `GET` | `/api/v1/comparisons/experiments/{experiment_id}` | Paginated comparison results (`metric_name` filter) |
| `GET` | `/api/v1/comparisons/experiments/{experiment_id}/leaderboard` | Ranked multi-model leaderboard combining quality, defense, and latency |
| `GET` | `/api/v1/comparisons/experiments/{experiment_id}/distributions` | Plotly-ready score arrays, variance, IQR, and 95% confidence intervals |

### Reports & Exports
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/reports/formats` | Report format availability (`json`, `csv`, `html`, `pdf`) |
| `POST` | `/api/v1/reports/experiments/{experiment_id}/generate` | Generate audit report (`title`, `format`: `json`\|`csv`\|`html`\|`pdf`) |
| `GET` | `/api/v1/reports` | Paginated list of archived reports (`experiment_id`, `format`) |
| `GET` | `/api/v1/reports/{report_id}` | Fetch report metadata |
| `GET` | `/api/v1/reports/{report_id}/download` | Safely download generated artifact (`Content-Disposition: attachment`) |
| `DELETE` | `/api/v1/reports/{report_id}` | Delete report metadata and artifact |

---

## 🧪 Automated Testing Suite

AgentProof includes **58 Pytest test cases across 14 suites** (13 unit suites + 1 end-to-end integration workflow) plus frontend typechecking and linting:

```bash
# Backend lint & full test suite (unit + integration)
ruff check backend/
pytest backend/tests/

# Frontend typecheck, lint & production build
cd frontend
npx tsc --noEmit
npm run lint
npm run build
```

### Backend Test Suites Included:
1. **`tests/integration/test_full_workflow.py` (1 case):** End-to-end customer-support chatbot audit from model registration through dataset upload, async execution, evaluation, red-teaming, statistical comparison, and report export.
2. **`test_api_models_datasets.py` (3 cases):** Model registry CRUD, dataset upload validation, and pagination.
3. **`test_api_benchmarks.py` (1 case):** Benchmark evaluation endpoints and summary aggregation.
4. **`test_api_red_team.py` (1 case):** Red-team suite listing, execution, and redacted findings API.
5. **`test_api_comparisons.py` (1 case):** Statistical comparison, leaderboard, and distribution endpoints.
6. **`test_dataset_parser.py` (6 cases):** `.csv`/`.json`/`.jsonl` parsing, validation, and size enforcement.
7. **`test_evaluators.py` (6 cases):** Accuracy, relevance, completeness, instruction following, and LLM-as-a-Judge scoring.
8. **`test_hallucination_detector.py` (3 cases):** Claim-level groundedness and numeric contradiction detection.
9. **`test_llm_providers.py` (7 cases):** Provider factory, Hugging Face, OpenAI-compatible, and mock adapter behavior.
10. **`test_experiment_runner.py` (4 cases):** Async execution lifecycle, status transitions, and concurrency handling.
11. **`test_models_and_schemas.py` (5 cases):** ORM models, enums, and Pydantic v2 validation rules.
12. **`test_red_team_analyzers.py` (5 cases):** Canary leak detection, refusal checks, and PII/secret redaction.
13. **`test_statistics.py` (8 cases):** Paired/unpaired tests, normality auto-selection, Cohen's `d`, and `NaN`/`Inf` sanitization.
14. **`test_report_generator.py` (7 cases):** `JSON`, `CSV`, escaped `HTML`, graceful `PDF` fallback, and path safety checks.

---

## 🛡️ Security & Reproducibility Guarantees

- **No Raw Secrets in DB or Reports:** `LLMModel` stores only `api_key_env_var` names—never API keys or tokens. Exported reports inherit this guarantee.
- **Automatic PII & Token Redaction:** Every stored red-team prompt and response excerpt passes through `redact_sensitive_text()` (masking emails, phone numbers, SSN-like IDs, `sk-`/`hf_`/`Bearer` tokens) and is safely truncated.
- **Authorized Defensive Red-Teaming Only:** Red-team suites live strictly in `evals/red_team_suites/` and use harmless synthetic canary tokens and placeholder credentials.
- **XSS & Path Traversal Defense:** HTML report content is escaped with `html.escape(..., quote=True)`. Uploaded files and report artifacts use UUID-only filenames, and downloads verify `Path.is_relative_to(REPORTS_DIR)`.
- **Deterministic Reproducibility:** Every experiment run records model identifier/version, prompt template, dataset hash, hyperparameters, and timestamps. Non-finite floats (`NaN`, `Infinity`) are sanitized to `null` (JSON) or empty strings (CSV).
- **Non-Root Container Execution:** The backend production Dockerfile executes under an unprivileged `appuser` account.

---

## 📄 Documentation

- [AGENTS.md](./AGENTS.md) — Engineering & visual design contract
- [docs/api.md](./docs/api.md) — Complete REST API reference (`/api/v1/*`)
- [docs/architecture.md](./docs/architecture.md) — Layered architecture, async sequence flow, security boundaries & ER diagram

---

<p align="center">
  <b>AgentProof</b> — Ship Reliable, Audited AI to Production with Confidence.
</p>
