"""REST endpoints for Dataset Manager (/api/v1/datasets)."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.dataset import DatasetItemRead, DatasetRead
from app.services.dataset_service import dataset_service

router = APIRouter()


@router.get(
    "",
    response_model=PaginatedResponse[DatasetRead],
    summary="List uploaded datasets",
)
async def list_datasets(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None, max_length=160),
    tag: str | None = Query(default=None, max_length=64),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[DatasetRead]:
    """Return paginated evaluation datasets matching optional filters."""
    items, total = await dataset_service.list_datasets(
        db,
        limit=limit,
        offset=offset,
        search=search,
        tag=tag,
    )
    return PaginatedResponse[DatasetRead](
        items=[DatasetRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/upload",
    response_model=DatasetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and parse a CSV/JSON/JSONL dataset",
)
async def upload_dataset(
    file: UploadFile = File(...),
    name: str = Form(..., min_length=1, max_length=160),
    description: str | None = Form(default=None),
    tags: str | None = Form(default=None),
    db: AsyncSession = Depends(get_db),
) -> DatasetRead:
    """Upload a dataset file, validate schema, compute SHA-256 hash, and persist items."""
    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
    dataset = await dataset_service.create_dataset_from_upload(
        db,
        name=name,
        description=description,
        tags=tag_list,
        upload_file=file,
    )
    return DatasetRead.model_validate(dataset)


@router.get(
    "/{dataset_id}",
    response_model=DatasetRead,
    summary="Get dataset metadata",
)
async def get_dataset(
    dataset_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> DatasetRead:
    """Retrieve metadata for a single dataset by ID."""
    dataset = await dataset_service.get_dataset(db, dataset_id)
    return DatasetRead.model_validate(dataset)


@router.get(
    "/{dataset_id}/items",
    response_model=PaginatedResponse[DatasetItemRead],
    summary="List parsed items in a dataset",
)
async def list_dataset_items(
    dataset_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    category: str | None = Query(default=None, max_length=120),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[DatasetItemRead]:
    """Return paginated rows parsed from the specified dataset."""
    items, total = await dataset_service.list_dataset_items(
        db,
        dataset_id=dataset_id,
        limit=limit,
        offset=offset,
        category=category,
    )
    return PaginatedResponse[DatasetItemRead](
        items=[DatasetItemRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.delete(
    "/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a dataset and its stored file",
)
async def delete_dataset(
    dataset_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a dataset record, cascading its items and removing the uploaded file."""
    await dataset_service.delete_dataset(db, dataset_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
