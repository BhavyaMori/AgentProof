"""Pydantic v2 DTO schemas for generated evaluation and security reports."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import ReportFormat
from app.schemas.common import ORMBaseModel


class ReportCreate(BaseModel):
    """Payload to create a report metadata record (kept for schema compatibility)."""

    experiment_id: UUID
    title: str = Field(..., min_length=1, max_length=200)
    format: ReportFormat
    file_path: str | None = Field(default=None, max_length=500)
    summary_json: dict[str, Any] = Field(default_factory=dict)


class ReportUpdate(BaseModel):
    """Partial update payload for a report metadata record."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    file_path: str | None = Field(default=None, max_length=500)
    summary_json: dict[str, Any] | None = None


class ReportGenerateRequest(BaseModel):
    """Request payload to generate and persist a server-side report."""

    title: str = Field(..., min_length=1, max_length=200)
    format: ReportFormat


class ReportRead(ORMBaseModel):
    """Serialized report metadata returned by the API."""

    id: UUID
    experiment_id: UUID
    title: str
    format: ReportFormat
    file_path: str | None = None
    summary_json: dict[str, Any] = Field(default_factory=dict)
    generated_at: datetime
    created_at: datetime
    updated_at: datetime


class ReportFormatsAvailabilityRead(BaseModel):
    """Runtime availability descriptor for each export format."""

    format: ReportFormat
    available: bool
    reason: str | None = None
    media_type: str
