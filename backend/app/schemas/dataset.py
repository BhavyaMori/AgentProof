"""Pydantic v2 schemas for evaluation datasets and items."""

import re
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.enums import DatasetFormat
from app.schemas.common import ORMBaseModel

_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class DatasetItemBase(BaseModel):
    """Shared fields for a single dataset item."""

    position: int = Field(..., ge=0)
    prompt: str = Field(..., min_length=1)
    expected_answer: str | None = None
    context: str | None = None
    category: str | None = Field(default=None, max_length=120)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class DatasetItemCreate(DatasetItemBase):
    """Payload to create a dataset item."""


class DatasetItemUpdate(BaseModel):
    """Partial update payload for a dataset item."""

    position: int | None = Field(default=None, ge=0)
    prompt: str | None = Field(default=None, min_length=1)
    expected_answer: str | None = None
    context: str | None = None
    category: str | None = Field(default=None, max_length=120)
    metadata_json: dict[str, Any] | None = None


class DatasetItemRead(DatasetItemBase, ORMBaseModel):
    """Response DTO for a dataset item."""

    id: UUID
    dataset_id: UUID
    created_at: datetime
    updated_at: datetime


class DatasetBase(BaseModel):
    """Shared fields for an evaluation dataset."""

    name: str = Field(..., min_length=1, max_length=160)
    description: str | None = None
    format: DatasetFormat
    file_path: str = Field(..., min_length=1, max_length=500)
    file_size_bytes: int = Field(default=0, ge=0)
    row_count: int = Field(default=0, ge=0)
    content_hash: str = Field(..., min_length=64, max_length=64)
    tags: list[str] = Field(default_factory=list)
    metadata_json: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Dataset name must not be empty.")
        return stripped

    @field_validator("content_hash")
    @classmethod
    def validate_sha256(cls, value: str) -> str:
        normalized = value.lower()
        if not _SHA256_PATTERN.match(normalized):
            raise ValueError("content_hash must be a valid 64-character SHA-256 hex digest.")
        return normalized


class DatasetCreate(DatasetBase):
    """Payload to create dataset metadata."""


class DatasetUpdate(BaseModel):
    """Partial update payload for dataset metadata."""

    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = None
    tags: list[str] | None = None
    metadata_json: dict[str, Any] | None = None


class DatasetRead(DatasetBase, ORMBaseModel):
    """Response DTO for a dataset."""

    id: UUID
    created_at: datetime
    updated_at: datetime
