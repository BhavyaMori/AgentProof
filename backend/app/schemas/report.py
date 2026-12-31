"""Pydantic v2 schemas for generated evaluation reports."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import ReportFormat
from app.schemas.common import ORMBaseModel


class ReportBase(BaseModel):
    """Shared fields for an exported evaluation report."""

    experiment_id: UUID
    title: str = Field(..., min_length=1, max_length=200)
    format: ReportFormat
    file_path: str | None = Field(default=None, max_length=500)
    summary_json: dict[str, Any] = Field(default_factory=dict)


class ReportCreate(ReportBase):
    """Payload to create a report record."""


class ReportUpdate(BaseModel):
    """Partial update payload for a report record."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    file_path: str | None = Field(default=None, max_length=500)
    summary_json: dict[str, Any] | None = None


class ReportRead(ReportBase, ORMBaseModel):
    """Response DTO for an exported evaluation report."""

    id: UUID
    generated_at: datetime
    created_at: datetime
    updated_at: datetime
