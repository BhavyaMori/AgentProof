"""Pydantic v2 schemas for experiments, model assignments, and runs."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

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
    """Payload to create a new experiment against a dataset or ad-hoc prompts."""

    model_ids: list[UUID] = Field(..., min_length=1)
    model_roles: dict[UUID, ExperimentModelRole] | None = None
    prompts: list[str] | None = None

    @field_validator("model_ids")
    @classmethod
    def deduplicate_model_ids(cls, value: list[UUID]) -> list[UUID]:
        unique = list(dict.fromkeys(value))
        if not unique:
            raise ValueError("At least one model_id is required.")
        return unique

    @field_validator("prompts")
    @classmethod
    def validate_prompts(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [prompt.strip() for prompt in value if prompt and prompt.strip()]
        if not cleaned:
            raise ValueError("Prompts list must contain at least one non-empty prompt.")
        return cleaned

    @model_validator(mode="after")
    def require_dataset_or_prompts(self) -> "ExperimentCreate":
        config_prompts = (
            self.config_json.get("prompts") if isinstance(self.config_json, dict) else None
        )
        has_config_prompts = isinstance(config_prompts, list) and any(
            isinstance(p, str) and p.strip() for p in config_prompts
        )
        if self.dataset_id is None and not self.prompts and not has_config_prompts:
            raise ValueError("Either 'dataset_id' or a non-empty 'prompts' list is required.")
        return self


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


class ExperimentRunCounts(BaseModel):
    """Aggregated run status counts for an experiment."""

    pending: int = Field(default=0, ge=0)
    running: int = Field(default=0, ge=0)
    completed: int = Field(default=0, ge=0)
    failed: int = Field(default=0, ge=0)
    total: int = Field(default=0, ge=0)


class ExperimentDetailRead(ExperimentRead):
    """Detailed experiment response including linked models and run status counts."""

    models: list[ExperimentModelRead] = Field(default_factory=list)
    run_counts: ExperimentRunCounts = Field(default_factory=ExperimentRunCounts)


class ExperimentDispatchResponse(BaseModel):
    """Response returned with HTTP 202 when an experiment run is queued."""

    experiment_id: UUID
    status: ExperimentStatus
    message: str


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
