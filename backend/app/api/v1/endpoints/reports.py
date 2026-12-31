"""REST endpoints for server-side report generation and export (/api/v1/reports)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.enums import ReportFormat
from app.schemas.common import PaginatedResponse
from app.schemas.report import (
    ReportFormatsAvailabilityRead,
    ReportGenerateRequest,
    ReportRead,
)
from app.services.reporting import report_service

router = APIRouter()


@router.get(
    "/formats",
    response_model=list[ReportFormatsAvailabilityRead],
    summary="List available report export formats",
)
async def list_report_formats() -> list[ReportFormatsAvailabilityRead]:
    """Return runtime availability for json, csv, html, and pdf exports."""
    formats = report_service.get_formats_availability()
    return [ReportFormatsAvailabilityRead(**item) for item in formats]


@router.post(
    "/experiments/{experiment_id}/generate",
    response_model=ReportRead,
    status_code=status.HTTP_201_CREATED,
    summary="Generate and persist a report for an experiment",
)
async def generate_report(
    experiment_id: UUID,
    payload: ReportGenerateRequest,
    db: AsyncSession = Depends(get_db),
) -> ReportRead:
    """Render an experiment report in JSON, CSV, HTML, or PDF and persist its metadata."""
    report = await report_service.generate_report(
        db,
        experiment_id=experiment_id,
        title=payload.title,
        fmt=payload.format,
    )
    return ReportRead.model_validate(report)


@router.get(
    "",
    response_model=PaginatedResponse[ReportRead],
    summary="List generated reports",
)
async def list_reports(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    experiment_id: UUID | None = Query(default=None),
    fmt: ReportFormat | None = Query(default=None, alias="format"),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ReportRead]:
    """Return paginated generated reports matching optional filters."""
    items, total = await report_service.list_reports(
        db,
        limit=limit,
        offset=offset,
        experiment_id=experiment_id,
        fmt=fmt,
    )
    return PaginatedResponse[ReportRead](
        items=[ReportRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{report_id}",
    response_model=ReportRead,
    summary="Get report metadata",
)
async def get_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> ReportRead:
    """Retrieve metadata for a single generated report."""
    report = await report_service.get_report(db, report_id)
    return ReportRead.model_validate(report)


@router.get(
    "/{report_id}/download",
    summary="Download a generated report artifact",
)
async def download_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """Serve a generated report file safely with Content-Disposition: attachment."""
    path, media_type, download_filename = await report_service.get_report_file(db, report_id)
    return FileResponse(
        path=path,
        media_type=media_type,
        filename=download_filename,
        headers={"Content-Disposition": f'attachment; filename="{download_filename}"'},
    )


@router.delete(
    "/{report_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a generated report",
)
async def delete_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a generated report record and its persisted file artifact."""
    await report_service.delete_report(db, report_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
