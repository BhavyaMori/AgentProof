# AgentProof Architecture

> Status: Phase 1 Scaffolding — Detailed diagrams and module specs will be expanded in subsequent phases.

## High-Level Layers

1. **Presentation Layer (`frontend/`):** React 18+, TypeScript, Vite, Tailwind CSS, TanStack Query, and Plotly charts following the Technical Precision Dark-First theme defined in `AGENTS.md`.
2. **API Layer (`backend/app/api/v1/`):** Versioned FastAPI routers handling validation, pagination, status codes, and standardized error envelopes.
3. **Domain Service Layer (`backend/app/services/`):** Isolated adapters and engines for LLM providers, evaluation frameworks, hallucination detection, red-teaming, guardrails, statistics, and report generation.
4. **Persistence Layer (`backend/app/models/`, PostgreSQL 16):** Typed SQLAlchemy 2.x ORM models managed via Alembic migrations.
5. **Evaluation Assets (`evals/`):** Benchmark definitions, `promptfoo` configs, authorized defensive red-team suites, and sample datasets.
