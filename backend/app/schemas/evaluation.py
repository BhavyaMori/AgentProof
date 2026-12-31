"""Pydantic v2 schemas for evaluation metric results."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import EvaluationMetric, ToolAdapter
from app.schemas.common import ORMBaseModel


class EvaluationResultBase(BaseModel):
    """Shared fields for an evaluation metric result."""

    experiment_run_id: UUID
    evaluator_name: str = Field(..., min_length=1, max_length=120)
    tool_adapter: ToolAdapter = ToolAdapter.INTERNAL
    metric_name: EvaluationMetric
    score: float | None = Field(default=None, ge=0.0, le=1.0)
    passed: bool | None = None
    rationale: str | None = None
    evidence_json: dict[str, Any] = Field(default_factory=dict)


class EvaluationResultCreate(EvaluationResultBase):
    """Payload to record an evaluation result."""


class EvaluationResultUpdate(BaseModel):
    """Partial update payload for an evaluation result."""

    score: float | None = Field(default=None, ge=0.0, le=1.0)
    passed: bool | None = None
    rationale: str | None = None
    evidence_json: dict[str, Any] | None = None


class EvaluationResultRead(EvaluationResultBase, ORMBaseModel):
    """Response DTO for an evaluation result."""

    id: UUID
    created_at: datetime
    updated_at: datetime
