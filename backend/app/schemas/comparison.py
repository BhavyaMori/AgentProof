"""Pydantic v2 schemas for statistical model comparisons, leaderboards, and distributions."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import EvaluationMetric
from app.schemas.common import ORMBaseModel


class CompareModelsRequest(BaseModel):
    """Request payload to compute and persist baseline-vs-candidate comparisons."""

    baseline_model_id: UUID
    candidate_model_id: UUID
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    test_preference: Literal["auto", "ttest", "wilcoxon", "mannwhitney"] = "auto"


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


class LeaderboardEntryRead(BaseModel):
    """Aggregated leaderboard row combining benchmark, latency, and security metrics."""

    rank: int = Field(..., ge=1)
    model_id: UUID
    model_name: str
    composite_score: float | None = None
    overall_mean_score: float | None = None
    eval_pass_rate: float | None = None
    red_team_pass_rate: float | None = None
    median_latency_ms: float | None = None
    p95_latency_ms: float | None = None
    evaluation_count: int = Field(..., ge=0)
    run_count: int = Field(..., ge=0)
    security_finding_count: int = Field(..., ge=0)
    metrics: dict[str, float | None] = Field(default_factory=dict)


class ModelDistributionSeriesRead(BaseModel):
    """Plotly-ready distribution series for one model and one evaluation metric."""

    model_id: UUID
    model_name: str
    metric_name: str
    sample_size: int = Field(..., ge=0)
    scores: list[float]
    mean: float | None = None
    median: float | None = None
    std: float | None = None
    variance: float | None = None
    min: float | None = None
    max: float | None = None
    iqr: float | None = None
    ci_95_low: float | None = None
    ci_95_high: float | None = None
    pass_rate: float | None = None


class DistributionsResponseRead(BaseModel):
    """Response payload containing per-model score distributions for plotting."""

    experiment_id: UUID
    metric_filter: str | None = None
    series: list[ModelDistributionSeriesRead]
