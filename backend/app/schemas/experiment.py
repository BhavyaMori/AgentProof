"""Pydantic v2 schemas for experiments, model assignments, and runs."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.enums import ExperimentStatus, ExperimentType, RunStatus
from app.schemas.common import ORMBaseModel

ExperimentModelRole = Literal["baseline", "candidate", "subject"]


class ExperimentModelBase(BaseModel):
    """Shared fields linking a model to an experiment."""

    model_id: UUID
    role: ExperimentModelRole | None = None


class ExperimentModelCreate(ExperimentModelBase):
    """Payload to attach a model to an experiment."""


class ExperimentModelRead(ExperimentModelBase, ORMBaseModel):
    """Response DTO for an experiment-model link."""

    id: UUID
    experiment_id: UUID
    created_at: datetime
    updated_at: datetime


class ExperimentBase(BaseModel):
    """Shared fields for an experiment."""

    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    experiment_type: ExperimentType
    dataset_id: UUID | None = None
    dataset_hash: str | None = Field(default=None, min_length=64, max_length=64)
    prompt_template: str | None = None
    config_json: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Experiment name must not be empty.")
        return stripped


class ExperimentCreate(ExperimentBase):
    """Payload to create a new experiment."""

    model_ids: list[UUID] = Field(default_factory=list)


class ExperimentUpdate(BaseModel):
    """Partial update payload for an experiment."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: ExperimentStatus | None = None
    prompt_template: str | None = None
    config_json: dict[str, Any] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None


class ExperimentRead(ExperimentBase, ORMBaseModel):
    """Response DTO for an experiment."""

    id: UUID
    status: ExperimentStatus
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class ExperimentRunBase(BaseModel):
    """Shared fields for an individual experiment run."""

    experiment_id: UUID
    model_id: UUID
    dataset_item_id: UUID | None = None
    prompt_rendered: str = Field(..., min_length=1)
    response_text: str | None = None
    status: RunStatus = RunStatus.PENDING
    latency_ms: float | None = Field(default=None, ge=0.0)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    error_message: str | None = None
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class ExperimentRunCreate(ExperimentRunBase):
    """Payload to record an experiment run."""


class ExperimentRunUpdate(BaseModel):
    """Partial update payload for an experiment run."""

    response_text: str | None = None
    status: RunStatus | None = None
    latency_ms: float | None = Field(default=None, ge=0.0)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    error_message: str | None = None
    raw_metadata: dict[str, Any] | None = None


class ExperimentRunRead(ExperimentRunBase, ORMBaseModel):
    """Response DTO for an experiment run."""

    id: UUID
    created_at: datetime
    updated_at: datetime
