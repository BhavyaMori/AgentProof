"""REST endpoints for the Model Registry (/api/v1/models)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.enums import ModelProvider
from app.schemas.common import PaginatedResponse
from app.schemas.llm_model import LLMModelCreate, LLMModelRead, LLMModelUpdate
from app.services.model_registry_service import model_registry_service

router = APIRouter()


@router.get(
    "",
    response_model=PaginatedResponse[LLMModelRead],
    summary="List registered LLM models",
)
async def list_models(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    provider: ModelProvider | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[LLMModelRead]:
    """Return paginated registered LLM models matching optional filters."""
    items, total = await model_registry_service.list_models(
        db,
        limit=limit,
        offset=offset,
        provider=provider,
        is_active=is_active,
        search=search,
    )
    return PaginatedResponse[LLMModelRead](
        items=[LLMModelRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=LLMModelRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new LLM model",
)
async def create_model(
    payload: LLMModelCreate,
    db: AsyncSession = Depends(get_db),
) -> LLMModelRead:
    """Register a new LLM model configuration (env-var name only, never raw secrets)."""
    model = await model_registry_service.create_model(db, payload)
    return LLMModelRead.model_validate(model)


@router.get(
    "/{model_id}",
    response_model=LLMModelRead,
    summary="Get a registered LLM model",
)
async def get_model(
    model_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> LLMModelRead:
    """Retrieve a single registered LLM model by ID."""
    model = await model_registry_service.get_model(db, model_id)
    return LLMModelRead.model_validate(model)


@router.patch(
    "/{model_id}",
    response_model=LLMModelRead,
    summary="Update a registered LLM model",
)
async def update_model(
    model_id: UUID,
    payload: LLMModelUpdate,
    db: AsyncSession = Depends(get_db),
) -> LLMModelRead:
    """Partially update a registered LLM model."""
    model = await model_registry_service.update_model(db, model_id, payload)
    return LLMModelRead.model_validate(model)


@router.delete(
    "/{model_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a registered LLM model",
)
async def delete_model(
    model_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a registered LLM model if not referenced by experiments."""
    await model_registry_service.delete_model(db, model_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
