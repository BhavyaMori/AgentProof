# AGENTS.md — AgentProof Engineering & Design Contract

> **MANDATORY:** Read and follow every rule in this file before creating, modifying, or deleting any code in this repository. Consistency across architecture, UI theme, API design, and security is non-negotiable.

## 1. Project Identity
- **Name:** AgentProof — AI Reliability, Evaluation & Red-Teaming Platform
- **Purpose:** Centralized infrastructure to test, benchmark, statistically compare, and security-audit LLMs before production deployment.
- **Core Modules:** Model Testing, Benchmark Evaluation, Response Evaluation, Hallucination Detection, Red Teaming, Security Evaluation, Model Comparison, Statistical Analysis, Report Generation, Experiment History.

## 2. Global Visual Theme & Look-and-Feel (UI Consistency Rules)
Every page, component, modal, table, and chart MUST share the exact same visual language — **Technical Precision Dark-First Theme** (inspired by modern observability & security consoles):

### Color Palette (CSS variables in `frontend/src/styles/globals.css` & `frontend/src/theme/tokens.ts`)
- **Primary Background (Canvas):** `#0B0F14`
- **Surface / Card Background:** `#121821`
- **Elevated Surface / Hover:** `#1A222E`
- **Primary Border:** `#243041` (1px solid, subtle)
- **Primary Text:** `#E6EDF3`
- **Secondary / Muted Text:** `#8B9BB4`
- **Brand Accent (Primary Action / Active State):** `#3B82F6` (Electric Blue)
- **Brand Accent Hover:** `#2563EB`
- **Semantic Status Colors (use consistently for metrics, badges, and Plotly charts):**
  - Success / Pass / Safe / Verified: `#10B981` (Emerald)
  - Warning / Moderate Risk / Review: `#F59E0B` (Amber)
  - Danger / Fail / Hallucination / Vulnerability: `#EF4444` (Coral Red)
  - Info / Neutral Metric / Baseline: `#6366F1` (Indigo)
  - Secondary Comparison Series: `#06B6D4` (Cyan)

### Typography & Spacing
- **UI Font:** `Inter`, sans-serif
- **Monospace Font (prompts, IDs, scores, JSON, logs, hashes):** `JetBrains Mono`, monospace
- **Border Radius:** Cards `12px`, Inputs/Buttons `8px`, Badges/Pills `9999px`
- **Spacing Scale:** Strictly use 4px/8px grid (`gap-2`, `gap-4`, `gap-6`, `p-4`, `p-6`)
- **Tabular Numbers:** Always apply `font-variant-numeric: tabular-nums` to scores, percentages, p-values, latency, and token counts.

### Layout Shell (Never deviate across pages)
- **Persistent Left Sidebar (240px desktop, collapsible on mobile):** Exact 7 navigation sections with Lucide icons:
  1. AI Evaluation Center (`/`)
  2. Model Testing (`/testing`)
  3. Benchmark Center (`/benchmarks`)
  4. Red Teaming (`/red-teaming`)
  5. Model Comparison (`/comparison`)
  6. Dataset Manager (`/datasets`)
  7. Reports (`/reports`)
- **Sticky Top Header (56px):** Page title, breadcrumb, active experiment status badge, quick search/command hint, and theme/action area.
- **Content Area:** Max width `1440px`, centered, consistent padding (`p-6`).
- **Cards:** Flat surface `#121821` with `1px solid #243041` border — NO heavy drop shadows or flashy gradients.
- **Charts (Plotly):** Always transparent paper/plot background, `#243041` subtle gridlines, `#8B9BB4` tick labels, `Inter` font, and the semantic palette above.

## 3. Frontend Engineering Rules
- **Stack:** React 18+, TypeScript (strict mode), Vite, Tailwind CSS, TanStack Query, Lucide Icons, `react-plotly.js`.
- **No `any` types.** Define explicit interfaces in `frontend/src/types/` mirroring backend Pydantic schemas.
- **No raw `fetch` inside components.** All API calls live in `frontend/src/services/` using a shared typed HTTP client (`api.ts`).
- **State Separation:** Server state via TanStack Query; local UI state via React hooks.
- **Required UX States:** Every data-fetching view MUST handle **Loading** (skeleton loaders), **Empty** (actionable empty state), and **Error** (clear inline alert with retry).
- **Reusable Primitives:** Always reuse `components/ui/` (Button, Card, Badge, Table, Modal, EmptyState, Skeleton) and `components/charts/` wrappers instead of duplicating styles.
- **No hardcoded colors.** Reference design tokens / Tailwind theme variables only.
- **Accessibility:** Semantic HTML, `aria-label` on icon-only buttons, keyboard-navigable modals, high contrast text.

## 4. Backend Engineering Rules
- **Stack:** Python 3.11+, FastAPI, SQLAlchemy 2.x (async or clean typed ORM), Alembic, Pydantic v2, PostgreSQL.
- **Layered Architecture:** Strictly separate:
  - `api/v1/endpoints/` → HTTP routing, request validation, status codes only. No business logic or raw SQL.
  - `services/` → Domain logic (LLM runners, evaluators, red-teaming, statistics, reporting).
  - `models/` → SQLAlchemy ORM database models.
  - `schemas/` → Pydantic v2 request/response DTOs.
  - `core/` → Config, database session, structured logging, security helpers.
- **API Conventions:**
  - Prefix all routes with `/api/v1/`.
  - Use plural nouns for resources (`/models`, `/datasets`, `/experiments`, `/reports`).
  - Consistent error envelope: `{ "detail": string, "error_code": string }`.
  - Paginate all list endpoints (`limit`, `offset`, `total`).
  - Validate file uploads (size limits, MIME/extension checks for CSV/JSON/JSONL).
- **Configuration & Secrets:**
  - Load all settings from environment variables via `pydantic-settings` in `core/config.py`.
  - Never hardcode API keys, DB credentials, or secrets. Never commit `.env`.
- **Async & Long-Running Jobs:** Model evaluations and red-teaming suites MUST NOT block HTTP request handlers; design services so they can execute asynchronously and persist status transitions (`pending` → `running` → `completed` | `failed`).
- **Type Hints & Docstrings:** Full Python type hints everywhere; concise docstrings on public classes/functions.

## 5. AI Evaluation & Security Rules
- **Provider Abstraction:** All LLM calls go through a common base interface in `services/llm_providers/` so Hugging Face, open-weight, and API models are interchangeable.
- **Deterministic Reproducibility:** Store model name, version/checkpoint, temperature, prompt template, dataset hash, and timestamp with every experiment run.
- **Safe Red-Teaming:** Red-team prompts and adversarial payloads are stored only in `evals/red_team_suites/` for authorized defensive testing. Never log raw secrets or unmasked PII.
- **Graceful Degradation:** External tool adapters (`inspect-ai`, `lm-evaluation-harness`, `promptfoo`, `garak`, PyRIT, Llama Guard) must fail cleanly with informative status messages if optional binaries or GPU weights are unavailable.

## 6. Testing & Code Quality Rules
- Every new backend endpoint or service requires Pytest unit tests in `backend/tests/unit/` (and integration tests where DB is involved).
- Keep functions small, cohesive, and single-responsibility.
- Format & lint: Python (`ruff` / `black`), TypeScript (`eslint` / `tsc --noEmit`).
- Before finishing any task, verify imports, types, and tests pass without breaking existing endpoints or UI shells.

## 7. Agent Workflow Rules
1. Always read `AGENTS.md` before planning edits.
2. Keep changes strictly scoped to the current prompt/task.
3. Never rename folders, change the theme palette, or alter existing API contracts without explicit user approval.
4. Update `README.md` or `docs/` only when new setup steps or endpoints are introduced.
5. Summarize files created/modified and exact commands to verify at the end of each task.
