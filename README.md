# AgentProof

**Centralized AI Reliability, Evaluation & Red-Teaming Platform**

AgentProof enables developers and AI engineering teams to register multiple LLMs, run identical prompts across models, evaluate response quality, detect hallucinations, execute adversarial red-teaming suites, perform statistical comparisons, track experiment history, and export audit-ready reports before deploying models to production.

---

## Key Capabilities

| # | Module | Description |
|---|--------|-------------|
| 1 | **Model Testing** | Register open-weight/API LLMs and run identical prompt sets across models side-by-side. |
| 2 | **Benchmark Evaluation** | Execute standardized evaluations using `inspect-ai` and `lm-evaluation-harness`. |
| 3 | **Response Evaluation** | Score accuracy, relevance, consistency, and completeness via rubrics & LLM-as-a-Judge. |
| 4 | **Hallucination Detection** | Flag unsupported claims, contradictions, and faithfulness failures. |
| 5 | **Red Teaming** | Run adversarial suites for prompt injection, jailbreaks, data leakage, and tool misuse. |
| 6 | **Security Evaluation** | Screen inputs and outputs with guardrail classifiers (e.g., Llama Guard). |
| 7 | **Model Comparison** | Compare multiple models head-to-head across quality, safety, latency, and cost metrics. |
| 8 | **Statistical Analysis** | Compute confidence intervals, significance tests, and effect sizes (SciPy / scikit-learn). |
| 9 | **Report Generation** | Export reproducible Markdown, JSON, and PDF evaluation & security audit reports. |
| 10 | **Experiment History** | Persist dataset hashes, model checkpoints, hyperparameters, and run lineage in PostgreSQL. |

---

## Architecture Overview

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

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, Uvicorn
- **Database:** PostgreSQL 16
- **Frontend:** React 18+, TypeScript (strict), Vite, Tailwind CSS, Plotly (`react-plotly.js`), Lucide Icons, TanStack Query
- **LLM Integration:** Hugging Face / open-weight models via provider-agnostic adapters
- **Evaluation:** `inspect-ai`, `lm-evaluation-harness`, LLM-as-a-Judge
- **Red-Teaming & Guardrails:** `promptfoo`, `garak`, PyRIT, Llama Guard
- **Statistics:** NumPy, Pandas, SciPy, scikit-learn
- **Testing:** Pytest (backend), Vitest (frontend)
- **DevOps:** Docker, Docker Compose, GitHub Actions

---

## Folder Structure

```text
AgentProof/
├── AGENTS.md                  # Mandatory engineering & design contract
├── README.md                  # Project overview & quick start
├── .env.example               # Environment variable template
├── .gitignore                 # VCS ignore rules
├── docker-compose.yml         # Local multi-service orchestration
├── Makefile                   # Common dev/test/lint shortcuts
├── .github/workflows/ci.yml   # CI pipeline skeleton
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml         # Dependencies, ruff & pytest config
│   ├── alembic.ini            # Database migration config
│   ├── alembic/versions/      # Migration scripts
│   ├── app/
│   │   ├── main.py            # FastAPI entrypoint
│   │   ├── core/              # Config, database, logging, security
│   │   ├── api/v1/            # Versioned REST routers & endpoints
│   │   ├── models/            # SQLAlchemy ORM models
│   │   ├── schemas/           # Pydantic v2 DTOs
│   │   ├── services/          # Domain logic (providers, evals, stats, etc.)
│   │   ├── workers/           # Async background job runners
│   │   └── utils/             # Shared helpers
│   └── tests/                 # Unit & integration test suites
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── styles/globals.css # Theme variables & base styles
│       ├── theme/tokens.ts    # Typed design tokens
│       ├── components/        # Layout shell, UI primitives, Plotly wrappers
│       ├── pages/             # 7 core console views
│       ├── hooks/             # Reusable React & query hooks
│       ├── services/api.ts    # Typed HTTP client
│       ├── types/             # TypeScript interfaces mirroring schemas
│       └── utils/             # Frontend utilities
├── evals/                     # Benchmarks, promptfoo, red-team suites, sample datasets
├── docs/                      # Architecture & API documentation
└── scripts/                   # Utility & automation scripts
```

---

## Quick Start

### 1. Environment Configuration
```bash
cp .env.example .env
```

### 2. Local Development

**Backend:**
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```
Health check: `GET http://localhost:8000/api/v1/health`

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```
App URL: `http://localhost:5173`

### 3. Docker Compose
```bash
docker compose up --build
```
Services:
- PostgreSQL 16: `localhost:5432`
- FastAPI Backend: `localhost:8000`
- React Frontend: `localhost:5173`

---

## Roadmap

- [x] **Phase 1:** Repository scaffolding, `AGENTS.md` contract, base configs & theme tokens
- [ ] **Phase 2:** Database schema, SQLAlchemy models, Alembic migrations & core CRUD APIs
- [ ] **Phase 3:** Frontend layout shell, reusable UI primitives & navigation across 7 views
- [ ] **Phase 4:** Provider-agnostic LLM adapter registry & Model Testing runner
- [ ] **Phase 5:** Dataset Manager & ingestion/validation pipeline
- [ ] **Phase 6:** Benchmark Center (`inspect-ai` & `lm-evaluation-harness` adapters)
- [ ] **Phase 7:** Response Evaluation (LLM-as-a-Judge) & Hallucination Detection
- [ ] **Phase 8:** Red Teaming & Guardrails (`promptfoo`, `garak`, PyRIT, Llama Guard)
- [ ] **Phase 9:** Model Comparison & Statistical Analysis engine
- [ ] **Phase 10:** Report Generation, CI/CD hardening & production deployment polish

---

## Contributing & Conventions

Before making any changes, read [AGENTS.md](./AGENTS.md). It defines the strict visual theme, layered architecture, API conventions, security boundaries, and testing rules for AgentProof.
