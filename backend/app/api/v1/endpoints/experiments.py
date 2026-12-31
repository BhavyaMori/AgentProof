"""REST endpoints for experiments and async execution (/api/v1/experiments)."""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ConflictError
from app.models.enums import ExperimentStatus, ExperimentType, RunStatus
from app.schemas.common import PaginatedResponse
from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentDetailRead,
    ExperimentDispatchResponse,
    ExperimentModelRead,
    ExperimentRead,
    ExperimentRunCounts,
    ExperimentRunRead,
)
from app.services.experiment_service import experiment_service
from app.workers.experiment_runner import dispatch_experiment_run

router = APIRouter()


@router.post(
    "",
    response_model=ExperimentDetailRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new experiment",
)
async def create_experiment(
    payload: ExperimentCreate,
    db: AsyncSession = Depends(get_db),
) -> ExperimentDetailRead:
    """Create a pending experiment linked to one or more models and a dataset or prompts."""
    experiment = await experiment_service.create_experiment(db, payload)
    counts = await experiment_service.get_run_counts(db, experiment.id)
    base = ExperimentRead.model_validate(experiment)
    return ExperimentDetailRead(
        **base.model_dump(),
        models=[ExperimentModelRead.model_validate(link) for link in experiment.model_links],
        run_counts=ExperimentRunCounts(**counts),
    )


@router.get(
    "",
    response_model=PaginatedResponse[ExperimentRead],
    summary="List experiments",
)
async def list_experiments(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    experiment_status: ExperimentStatus | None = Query(default=None, alias="status"),
    experiment_type: ExperimentType | None = Query(default=None),
    dataset_id: UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ExperimentRead]:
    """Return paginated experiments matching optional filters."""
    items, total = await experiment_service.list_experiments(
        db,
        limit=limit,
        offset=offset,
        status=experiment_status,
        experiment_type=experiment_type,
        dataset_id=dataset_id,
    )
    return PaginatedResponse[ExperimentRead](
        items=[ExperimentRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{experiment_id}",
    response_model=ExperimentDetailRead,
    summary="Get experiment details and run counts",
)
async def get_experiment(
    experiment_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> ExperimentDetailRead:
    """Retrieve a single experiment with linked models and aggregated run status counts."""
    experiment = await experiment_service.get_experiment(db, experiment_id)
    counts = await experiment_service.get_run_counts(db, experiment.id)
    base = ExperimentRead.model_validate(experiment)
    return ExperimentDetailRead(
        **base.model_dump(),
        models=[ExperimentModelRead.model_validate(link) for link in experiment.model_links],
        run_counts=ExperimentRunCounts(**counts),
    )


@router.post(
    "/{experiment_id}/run",
    response_model=ExperimentDispatchResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Dispatch asynchronous experiment execution",
)
async def run_experiment(
    experiment_id: UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> ExperimentDispatchResponse:
    """Validate experiment state and queue non-blocking background execution."""
    experiment = await experiment_service.get_experiment(db, experiment_id)
    if experiment.status not in {ExperimentStatus.PENDING, ExperimentStatus.FAILED}:
        raise ConflictError(
            f"Experiment '{experiment_id}' cannot be started from status "
            f"'{experiment.status.value}'."
        )

    dispatch_experiment_run(background_tasks, experiment.id)
    return ExperimentDispatchResponse(
        experiment_id=experiment.id,
        status=experiment.status,
        message="Experiment execution queued.",
    )


@router.post(
    "/{experiment_id}/cancel",
    response_model=ExperimentRead,
    summary="Cancel a pending or running experiment",
)
async def cancel_experiment(
    experiment_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> ExperimentRead:
    """Request cancellation of a pending or running experiment."""
    experiment = await experiment_service.mark_cancelled(db, experiment_id)
    return ExperimentRead.model_validate(experiment)


@router.get(
    "/{experiment_id}/runs",
    response_model=PaginatedResponse[ExperimentRunRead],
    summary="List experiment prompt runs",
)
async def list_experiment_runs(
    experiment_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    model_id: UUID | None = Query(default=None),
    run_status: RunStatus | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ExperimentRunRead]:
    """Return paginated individual `(model, prompt)` run records for an experiment."""
    items, total = await experiment_service.list_experiment_runs(
        db,
        experiment_id=experiment_id,
        limit=limit,
        offset=offset,
        model_id=model_id,
        status=run_status,
    )
    return PaginatedResponse[ExperimentRunRead](
        items=[ExperimentRunRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.delete(
    "/{experiment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an experiment",
)
async def delete_experiment(
    experiment_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete an experiment and its associated model links and runs."""
    await experiment_service.delete_experiment(db, experiment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
