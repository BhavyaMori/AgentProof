# AgentProof API Documentation

> Base URL: `http://localhost:8000/api/v1`

## Conventions

- All routes are prefixed with `/api/v1/`.
- Resources use plural nouns (`/models`, `/datasets`, `/experiments`, `/reports`).
- Error envelope: `{ "detail": string, "error_code": string }`.
- List endpoints support pagination (`limit`, `offset`, `total`).

## Implemented Endpoints (Phase 1)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/health` | Service liveness check (`{ "status": "ok", "service": "agentproof-api" }`). |

## Planned Endpoint Modules (Phase 2+)

- `/models`
- `/datasets`
- `/experiments`
- `/benchmarks`
- `/red-team`
- `/comparisons`
- `/reports`
