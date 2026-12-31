"""Pydantic v2 schemas for evaluation metric results and benchmark summaries."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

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


class EvaluateExperimentRequest(BaseModel):
    """Request payload to dispatch evaluators against a completed experiment."""

    evaluator_names: list[str] = Field(..., min_length=1)
    judge_model_id: UUID | None = None
    threshold: float = Field(default=0.7, ge=0.0, le=1.0)

    @field_validator("evaluator_names")
    @classmethod
    def deduplicate_names(cls, value: list[str]) -> list[str]:
        cleaned = list(dict.fromkeys(name.strip() for name in value if name and name.strip()))
        if not cleaned:
            raise ValueError("At least one evaluator name is required.")
        return cleaned


class EvaluateExperimentDispatchResponse(BaseModel):
    """HTTP 202 response when background evaluation is queued."""

    experiment_id: UUID
    evaluator_names: list[str]
    message: str


class EvaluatorInfoRead(BaseModel):
    """Availability and metadata for a built-in evaluator or external adapter."""

    name: str
    metric: str
    tool_adapter: str
    available: bool
    requires_judge_model: bool = False
    description: str
    reason: str | None = None


class MetricSummaryItem(BaseModel):
    """Aggregated metric stats for a single model and metric (0.0-1.0, higher is better)."""

    metric_name: str
    count: int = Field(..., ge=0)
    mean_score: float = Field(..., ge=0.0, le=1.0)
    min_score: float = Field(..., ge=0.0, le=1.0)
    max_score: float = Field(..., ge=0.0, le=1.0)
    pass_rate: float = Field(..., ge=0.0, le=1.0)


class ModelMetricsSummary(BaseModel):
    """Aggregated evaluation summary for one model within an experiment."""

    model_id: UUID
    model_name: str
    overall_mean_score: float = Field(..., ge=0.0, le=1.0)
    total_evaluations: int = Field(..., ge=0)
    metrics: list[MetricSummaryItem] = Field(default_factory=list)


class ExperimentMetricsSummaryRead(BaseModel):
    """Experiment-level aggregated evaluation metrics grouped by model."""

    experiment_id: UUID
    metric_direction: str = "higher_is_better_0_to_1"
    total_evaluations: int = Field(..., ge=0)
    overall_mean_score: float | None = Field(default=None, ge=0.0, le=1.0)
    models: list[ModelMetricsSummary] = Field(default_factory=list)
