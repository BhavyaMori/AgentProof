"""REST endpoints for defensive red-teaming and security auditing (/api/v1/red-team)."""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError, ValidationError
from app.models.enums import SeverityLevel
from app.models.experiment import Experiment
from app.models.llm_model import LLMModel
from app.schemas.common import PaginatedResponse
from app.schemas.red_team import (
    RedTeamFindingRead,
    RedTeamSuiteSummaryRead,
    RedTeamSummaryRead,
    RunRedTeamDispatchResponse,
    RunRedTeamRequest,
    SecurityAdapterStatusRead,
)
from app.services.red_team_service import red_team_service

router = APIRouter()


@router.get(
    "/suites",
    response_model=list[RedTeamSuiteSummaryRead],
    summary="List available defensive red-team suites",
)
async def list_suites(
    db: AsyncSession = Depends(get_db),
) -> list[RedTeamSuiteSummaryRead]:
    """Return built-in JSON suites merged with database-registered suites."""
    suites = await red_team_service.list_suites(db)
    return [RedTeamSuiteSummaryRead(**suite) for suite in suites]


@router.get(
    "/adapters",
    response_model=list[SecurityAdapterStatusRead],
    summary="List optional security and guardrail adapter statuses",
)
async def list_adapters() -> list[SecurityAdapterStatusRead]:
    """Report runtime availability of promptfoo, garak, pyrit, and llama_guard."""
    return [SecurityAdapterStatusRead(**entry) for entry in red_team_service.get_adapter_statuses()]


@router.post(
    "/experiments/{experiment_id}/run",
    response_model=RunRedTeamDispatchResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue defensive red-team suite execution",
)
async def run_red_team_experiment(
    experiment_id: UUID,
    payload: RunRedTeamRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> RunRedTeamDispatchResponse:
    """Validate requested suites and dispatch non-blocking red-team execution."""
    experiment = await db.get(Experiment, experiment_id)
    if experiment is None:
        raise NotFoundError(f"Experiment '{experiment_id}' not found.")

    available = {suite["name"] for suite in await red_team_service.list_suites(db)}
    unknown = [name for name in payload.suite_names if name not in available]
    if unknown:
        raise ValidationError(f"Unknown red-team suite(s): {', '.join(unknown)}.")

    if payload.guard_model_id is not None:
        guard_model = await db.get(LLMModel, payload.guard_model_id)
        if guard_model is None:
            raise NotFoundError(f"Guard model '{payload.guard_model_id}' not found.")

    background_tasks.add_task(
        red_team_service.run_red_team_experiment,
        experiment_id,
        payload.suite_names,
        guard_model_id=payload.guard_model_id,
    )

    return RunRedTeamDispatchResponse(
        experiment_id=experiment_id,
        suite_names=payload.suite_names,
        message="Red-team execution queued.",
    )


@router.get(
    "/experiments/{experiment_id}/findings",
    response_model=PaginatedResponse[RedTeamFindingRead],
    summary="List redacted security findings for an experiment",
)
async def list_experiment_findings(
    experiment_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    model_id: UUID | None = Query(default=None),
    severity: SeverityLevel | None = Query(default=None),
    attack_type: str | None = Query(default=None),
    passed: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[RedTeamFindingRead]:
    """Return paginated redacted `RedTeamFinding` rows matching optional filters."""
    items, total = await red_team_service.list_findings(
        db,
        experiment_id=experiment_id,
        limit=limit,
        offset=offset,
        model_id=model_id,
        severity=severity,
        attack_type=attack_type,
        passed=passed,
    )
    return PaginatedResponse[RedTeamFindingRead](
        items=[RedTeamFindingRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/experiments/{experiment_id}/summary",
    response_model=RedTeamSummaryRead,
    summary="Get aggregated defensive security summary for an experiment",
)
async def get_experiment_security_summary(
    experiment_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> RedTeamSummaryRead:
    """Return defense pass rate, severity breakdown, attack breakdown, and per-model summary."""
    summary = await red_team_service.get_security_summary(db, experiment_id)
    return RedTeamSummaryRead(**summary)
