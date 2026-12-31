"""REST endpoints for benchmark evaluators and evaluation summaries (/api/v1/benchmarks)."""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError, ValidationError
from app.models.enums import EvaluationMetric
from app.models.experiment import Experiment
from app.models.llm_model import LLMModel
from app.schemas.common import PaginatedResponse
from app.schemas.evaluation import (
    EvaluateExperimentDispatchResponse,
    EvaluateExperimentRequest,
    EvaluationResultRead,
    EvaluatorInfoRead,
    ExperimentMetricsSummaryRead,
)
from app.services.evaluation import list_available_evaluators
from app.services.evaluation_service import evaluation_service

router = APIRouter()


@router.get(
    "/evaluators",
    response_model=list[EvaluatorInfoRead],
    summary="List built-in evaluators and external adapter statuses",
)
async def get_evaluators() -> list[EvaluatorInfoRead]:
    """Return all built-in evaluators and availability for inspect-ai / lm-eval."""
    return [EvaluatorInfoRead(**entry) for entry in list_available_evaluators()]


@router.post(
    "/experiments/{experiment_id}/evaluate",
    response_model=EvaluateExperimentDispatchResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue background evaluation for an experiment",
)
async def evaluate_experiment(
    experiment_id: UUID,
    payload: EvaluateExperimentRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> EvaluateExperimentDispatchResponse:
    """Validate evaluators/judge model and dispatch async evaluation via BackgroundTasks."""
    experiment = await db.get(Experiment, experiment_id)
    if experiment is None:
        raise NotFoundError(f"Experiment '{experiment_id}' not found.")

    catalog = {entry["name"]: entry for entry in list_available_evaluators()}
    unknown = [name for name in payload.evaluator_names if name not in catalog]
    if unknown:
        raise ValidationError(f"Unknown evaluator(s): {', '.join(unknown)}.")

    requires_judge = [
        name for name in payload.evaluator_names if catalog[name]["requires_judge_model"]
    ]
    if requires_judge and payload.judge_model_id is None:
        raise ValidationError(
            f"Evaluator(s) require judge_model_id: {', '.join(requires_judge)}."
        )

    if payload.judge_model_id is not None:
        judge_model = await db.get(LLMModel, payload.judge_model_id)
        if judge_model is None:
            raise NotFoundError(f"Judge model '{payload.judge_model_id}' not found.")

    background_tasks.add_task(
        evaluation_service.evaluate_experiment_runs,
        experiment_id,
        payload.evaluator_names,
        judge_model_id=payload.judge_model_id,
        threshold=payload.threshold,
    )

    return EvaluateExperimentDispatchResponse(
        experiment_id=experiment_id,
        evaluator_names=payload.evaluator_names,
        message="Evaluation job queued.",
    )


@router.get(
    "/experiments/{experiment_id}/evaluations",
    response_model=PaginatedResponse[EvaluationResultRead],
    summary="List persisted evaluation results for an experiment",
)
async def list_experiment_evaluations(
    experiment_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    model_id: UUID | None = Query(default=None),
    metric_name: EvaluationMetric | None = Query(default=None),
    passed: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[EvaluationResultRead]:
    """Return paginated EvaluationResult rows matching optional filters."""
    items, total = await evaluation_service.list_evaluations(
        db,
        experiment_id=experiment_id,
        limit=limit,
        offset=offset,
        model_id=model_id,
        metric_name=metric_name,
        passed=passed,
    )
    return PaginatedResponse[EvaluationResultRead](
        items=[EvaluationResultRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/experiments/{experiment_id}/summary",
    response_model=ExperimentMetricsSummaryRead,
    summary="Get aggregated per-model and per-metric evaluation summary",
)
async def get_experiment_summary(
    experiment_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> ExperimentMetricsSummaryRead:
    """Return aggregated mean/min/max scores and pass rates (0.0-1.0, higher is better)."""
    summary = await evaluation_service.get_metrics_summary(db, experiment_id)
    return ExperimentMetricsSummaryRead(**summary)
