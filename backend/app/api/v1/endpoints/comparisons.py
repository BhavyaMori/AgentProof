"""REST endpoints for statistical model comparisons (/api/v1/comparisons)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.enums import EvaluationMetric
from app.schemas.common import PaginatedResponse
from app.schemas.comparison import (
    CompareModelsRequest,
    ComparisonResultRead,
    DistributionsResponseRead,
    LeaderboardEntryRead,
)
from app.services.comparison_service import comparison_service

router = APIRouter()


@router.post(
    "/experiments/{experiment_id}",
    response_model=list[ComparisonResultRead],
    status_code=status.HTTP_200_OK,
    summary="Compute and persist statistical comparison between two models",
)
async def compare_experiment_models(
    experiment_id: UUID,
    payload: CompareModelsRequest,
    db: AsyncSession = Depends(get_db),
) -> list[ComparisonResultRead]:
    """Run paired/unpaired significance tests and persist ComparisonResult rows."""
    results = await comparison_service.compare_models(
        db,
        experiment_id,
        payload.baseline_model_id,
        payload.candidate_model_id,
        alpha=payload.alpha,
        test_preference=payload.test_preference,
    )
    return [ComparisonResultRead.model_validate(item) for item in results]


@router.get(
    "/experiments/{experiment_id}",
    response_model=PaginatedResponse[ComparisonResultRead],
    summary="List persisted statistical comparison results for an experiment",
)
async def list_experiment_comparisons(
    experiment_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    metric_name: EvaluationMetric | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ComparisonResultRead]:
    """Return paginated ComparisonResult rows matching optional metric filter."""
    items, total = await comparison_service.list_comparisons(
        db,
        experiment_id,
        limit=limit,
        offset=offset,
        metric_name=metric_name,
    )
    return PaginatedResponse[ComparisonResultRead](
        items=[ComparisonResultRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/experiments/{experiment_id}/leaderboard",
    response_model=list[LeaderboardEntryRead],
    summary="Get ranked model leaderboard for an experiment",
)
async def get_experiment_leaderboard(
    experiment_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> list[LeaderboardEntryRead]:
    """Return models ranked by composite evaluation and red-team safety score."""
    entries = await comparison_service.get_leaderboard(db, experiment_id)
    return [LeaderboardEntryRead(**entry) for entry in entries]


@router.get(
    "/experiments/{experiment_id}/distributions",
    response_model=DistributionsResponseRead,
    summary="Get Plotly-ready per-model score distributions",
)
async def get_experiment_distributions(
    experiment_id: UUID,
    metric_name: EvaluationMetric | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> DistributionsResponseRead:
    """Return score arrays, CIs, and summary stats for box/violin/bar charts."""
    payload = await comparison_service.get_distributions(
        db,
        experiment_id,
        metric_name=metric_name,
    )
    return DistributionsResponseRead(**payload)
