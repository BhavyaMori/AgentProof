"""Pydantic v2 schemas for statistical model comparison results."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import EvaluationMetric
from app.schemas.common import ORMBaseModel


class ComparisonResultBase(BaseModel):
    """Shared fields for a baseline-vs-candidate statistical comparison."""

    experiment_id: UUID
    baseline_model_id: UUID
    candidate_model_id: UUID
    metric_name: EvaluationMetric
    sample_size: int = Field(..., ge=1)
    baseline_mean: float
    candidate_mean: float
    baseline_variance: float | None = Field(default=None, ge=0.0)
    candidate_variance: float | None = Field(default=None, ge=0.0)
    precision: float | None = Field(default=None, ge=0.0, le=1.0)
    recall: float | None = Field(default=None, ge=0.0, le=1.0)
    f1_score: float | None = Field(default=None, ge=0.0, le=1.0)
    stat_test_name: str | None = Field(default=None, max_length=120)
    p_value: float | None = Field(default=None, ge=0.0, le=1.0)
    is_significant: bool | None = None
    summary_json: dict[str, Any] = Field(default_factory=dict)


class ComparisonResultCreate(ComparisonResultBase):
    """Payload to store a comparison result."""


class ComparisonResultRead(ComparisonResultBase, ORMBaseModel):
    """Response DTO for a comparison result."""

    id: UUID
    created_at: datetime
    updated_at: datetime
