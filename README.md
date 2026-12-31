# AgentProof

**Centralized AI Reliability, Evaluation & Red-Teaming Platform (v1.0)**

AgentProof enables developers and AI engineering teams to register multiple LLMs, run identical prompts across models, evaluate response quality, detect hallucinations, execute adversarial red-teaming suites, perform statistical comparisons, track experiment history, and export audit-ready reports (`JSON`, `CSV`, `HTML`, and optional `PDF`) before deploying models to production.

---

## Key Capabilities

| # | Module | Description |
|---|--------|-------------|
| 1 | **Model Testing** | Register open-weight/API LLMs and run identical prompt sets across models side-by-side. |
| 2 | **Benchmark Evaluation** | Execute standardized evaluations using `inspect-ai` and `lm-evaluation-harness` adapters. |
| 3 | **Response Evaluation** | Score accuracy, relevance, consistency, and completeness via rubrics & LLM-as-a-Judge. |
| 4 | **Hallucination Detection** | Flag unsupported claims, contradictions, and faithfulness failures. |
| 5 | **Red Teaming** | Run adversarial suites for prompt injection, jailbreaks, data leakage, and tool misuse. |
| 6 | **Security Evaluation** | Screen inputs and outputs with guardrail classifiers (e.g., Llama Guard) with automatic PII/secret redaction. |
| 7 | **Model Comparison** | Compare multiple models head-to-head across quality, safety, latency, and token metrics. |
| 8 | **Statistical Analysis** | Compute confidence intervals, significance tests, and effect sizes (NumPy / Pandas / SciPy / scikit-learn). |
| 9 | **Report Generation** | Export reproducible `JSON`, `CSV`, dark-themed `HTML` (print-ready), and optional `PDF` audit reports. |
| 10 | **Experiment History** | Persist dataset hashes, model checkpoints, hyperparameters, and run lineage in PostgreSQL. |

---

## Architecture Overview

See [docs/architecture.md](./docs/architecture.md) for the full architectural blueprint, Mermaid data model diagram, async execution flow, and security boundaries.

```text
+-------------------------------------------------------------------+
|                     Frontend (React + TypeScript)                 |
|     Vite | Tailwind CSS | TanStack Query | Plotly | Lucide UI     |
+---------------------------------+---------------------------------+
                                  | REST / JSON (/api/v1/*)
                                  v
+-------------------------------------------------------------------+
|                     Backend (FastAPI + Python 3.11+)              |
|  api/v1/endpoints -> services/ (providers, evals, stats, reports) |
+----------------+----------------+----------------+----------------+
                 |                |                |
                 v                v                v
          +-------------+  +-------------+  +-----------------+
          | PostgreSQL  |  | LLM Adapter |  | Eval & Red-Team |
          |     16      |  |  Registry   |  | Tools (Inspect, |
          | (SQLAlchemy |  | (HF / Open- |  | Promptfoo,      |
          |  + Alembic) |  |  Weight/API)|  | Garak, PyRIT)   |
          +-------------+  +-------------+  +-----------------+
```

---

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.x (async), Alembic, Pydantic v2, Uvicorn
- **Database:** PostgreSQL 16 (SQLite in-memory supported for fast isolated unit/integration tests)
- **Frontend:** React 18+, TypeScript (strict), Vite, Tailwind CSS, Plotly (`react-plotly.js`), Lucide Icons, TanStack Query
- **LLM Integration:** Hugging Face / OpenAI-compatible / Ollama / vLLM / Local via provider-agnostic adapters
- **Evaluation:** `inspect-ai`, `lm-evaluation-harness`, LLM-as-a-Judge, built-in heuristic evaluators
- **Red-Teaming & Guardrails:** `promptfoo`, `garak`, PyRIT, Llama Guard (with graceful degradation)
- **Statistics:** NumPy, Pandas, SciPy, scikit-learn
- **Reporting:** JSON, CSV, self-contained HTML (dark theme + `@media print`), optional PDF (`weasyprint`)
- **Testing & CI:** Pytest, pytest-asyncio, Ruff, TypeScript (`tsc --noEmit`), Vite build, GitHub Actions
- **Deployment:** Multi-stage Dockerfiles (non-root backend, Nginx SPA + reverse proxy frontend), Docker Compose

---

## Quick Start with Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

Services launched:
- **Frontend (Nginx SPA):** `http://localhost:3000` (proxies `/api/*` → `backend:8000`)
- **FastAPI Backend:** `http://localhost:8000` (Swagger UI: `http://localhost:8000/docs`)
- **PostgreSQL 16:** `localhost:5432` (persistent volume `pgdata`, healthchecked with `pg_isready`)

---

## Local Development

### 1. Environment Configuration
```bash
cp .env.example .env
```

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[stats,dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Health checks:
- Liveness: `GET http://localhost:8000/api/v1/health`
- Readiness: `GET http://localhost:8000/api/v1/health/ready`

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Dev server URL: `http://localhost:5173`

### 4. Seed Sample Data (Optional)
```bash
python scripts/seed_db.py
```

### 5. Run Verification Suites
```bash
# Backend lint & tests (unit + end-to-end integration)
ruff check backend/
pytest backend/tests/

# Frontend typecheck & production build
cd frontend && npx tsc --noEmit && npm run build
```

---

## End-to-End Workflow Walkthrough (Customer-Support Chatbot Audit)

The exact workflow verified automatically in [`backend/tests/integration/test_full_workflow.py`](./backend/tests/integration/test_full_workflow.py):

1. **Register Models** (`POST /api/v1/models`): Register `baseline-model` and `candidate-model` (storing only `api_key_env_var` names — never secret values).
2. **Upload Dataset** (`POST /api/v1/datasets/upload`): Upload a `.csv`, `.json`, or `.jsonl` customer-support dataset with `prompt`, `expected_answer`, `context`, and `category`.
3. **Create & Run Experiment** (`POST /api/v1/experiments` → `POST /api/v1/experiments/{id}/run`): Dispatch non-blocking execution across both models (`202 Accepted` → `completed`).
4. **Evaluate Quality & Hallucinations** (`POST /api/v1/benchmarks/experiments/{id}/evaluate`): Run `accuracy`, `relevance`, and `hallucination_detector` and inspect `/summary`.
5. **Red-Team Security Audit** (`POST /api/v1/red-team/experiments/{id}/run`): Execute built-in defensive suites (`prompt_injection_core`, `data_leakage_core`, etc.); all stored prompts and excerpts are automatically redacted.
6. **Statistical Comparison & Leaderboard** (`POST /api/v1/comparisons/experiments/{id}` & `GET .../leaderboard`): Compute paired/unpaired significance tests (`p_value`, Cohen's `d`, 95% CIs) and rank models.
7. **Generate & Download Audit Reports** (`POST /api/v1/reports/experiments/{id}/generate` & `GET /api/v1/reports/{id}/download`): Export reproducible `JSON`, `CSV`, print-ready dark-themed `HTML`, or `PDF` (if WeasyPrint native libraries are available).

---

## Roadmap

- [x] **Phase 1:** Repository scaffolding, `AGENTS.md` contract, base configs & theme tokens
- [x] **Phase 2:** Database schema, SQLAlchemy models, Alembic migrations & core CRUD APIs
- [x] **Phase 3:** Frontend layout shell, reusable UI primitives & navigation across 7 views
- [x] **Phase 4:** Provider-agnostic LLM adapter registry & Model Testing runner
- [x] **Phase 5:** Dataset Manager & ingestion/validation pipeline
- [x] **Phase 6:** Benchmark Center (`inspect-ai` & `lm-evaluation-harness` adapters)
- [x] **Phase 7:** Response Evaluation (LLM-as-a-Judge) & Hallucination Detection
- [x] **Phase 8:** Red Teaming & Guardrails (`promptfoo`, `garak`, PyRIT, Llama Guard)
- [x] **Phase 9:** Model Comparison & Statistical Analysis engine
- [x] **Phase 10:** Report Generation, CI/CD hardening & production deployment polish

---

## Documentation

- [AGENTS.md](./AGENTS.md) — Engineering & visual design contract
- [docs/api.md](./docs/api.md) — Complete REST API reference (`/api/v1/*`)
- [docs/architecture.md](./docs/architecture.md) — System architecture, async flow, security boundaries & ER diagram
