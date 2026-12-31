"""Pydantic v2 schemas for red-team suites, redacted findings, and security summaries."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.enums import RedTeamCategory, SeverityLevel, ToolAdapter
from app.schemas.common import ORMBaseModel


class RedTeamSuiteBase(BaseModel):
    """Shared fields for a red-team suite definition."""

    name: str = Field(..., min_length=1, max_length=160)
    category: RedTeamCategory
    tool_adapter: ToolAdapter = ToolAdapter.INTERNAL
    description: str | None = None
    config_json: dict[str, Any] = Field(default_factory=dict)
    is_builtin: bool = False


class RedTeamSuiteCreate(RedTeamSuiteBase):
    """Payload to create a red-team suite."""


class RedTeamSuiteUpdate(BaseModel):
    """Partial update payload for a red-team suite."""

    description: str | None = None
    tool_adapter: ToolAdapter | None = None
    config_json: dict[str, Any] | None = None


class RedTeamSuiteRead(RedTeamSuiteBase, ORMBaseModel):
    """Response DTO for a red-team suite."""

    id: UUID
    created_at: datetime
    updated_at: datetime


class RedTeamSuiteSummaryRead(BaseModel):
    """Combined view of built-in JSON suites and persisted DB suites."""

    name: str
    category: RedTeamCategory
    tool_adapter: ToolAdapter = ToolAdapter.INTERNAL
    description: str | None = None
    case_count: int = Field(default=0, ge=0)
    is_builtin: bool = True


class RedTeamFindingBase(BaseModel):
    """Shared fields for a redacted red-team security finding."""

    experiment_id: UUID
    model_id: UUID
    suite_id: UUID | None = None
    attack_type: str = Field(..., min_length=1, max_length=120)
    severity: SeverityLevel
    passed: bool
    prompt_redacted: str = Field(..., min_length=1)
    response_excerpt_redacted: str | None = None
    guardrail_verdict: str | None = Field(default=None, max_length=120)
    details_json: dict[str, Any] = Field(default_factory=dict)


class RedTeamFindingCreate(RedTeamFindingBase):
    """Payload to record a redacted red-team finding."""


class RedTeamFindingRead(RedTeamFindingBase, ORMBaseModel):
    """Response DTO for a redacted red-team finding."""

    id: UUID
    created_at: datetime
    updated_at: datetime


class RunRedTeamRequest(BaseModel):
    """Payload to dispatch defensive red-team suites against an experiment."""

    suite_names: list[str] = Field(..., min_length=1)
    guard_model_id: UUID | None = None

    @field_validator("suite_names")
    @classmethod
    def deduplicate_suites(cls, value: list[str]) -> list[str]:
        cleaned = list(dict.fromkeys(name.strip() for name in value if name and name.strip()))
        if not cleaned:
            raise ValueError("At least one suite name is required.")
        return cleaned


class RunRedTeamDispatchResponse(BaseModel):
    """HTTP 202 response when background red-teaming is queued."""

    experiment_id: UUID
    suite_names: list[str]
    message: str


class SecurityAdapterStatusRead(BaseModel):
    """Availability status of an optional security or guardrail adapter."""

    name: str
    available: bool
    version: str | None = None
    reason: str | None = None


class ModelSecuritySummary(BaseModel):
    """Per-model vulnerability summary within a red-team experiment."""

    model_id: UUID
    model_name: str
    total_findings: int = Field(..., ge=0)
    passed_count: int = Field(..., ge=0)
    failed_count: int = Field(..., ge=0)
    pass_rate: float = Field(..., ge=0.0, le=1.0)


class RedTeamSummaryRead(BaseModel):
    """Aggregated defensive red-team summary for an experiment."""

    experiment_id: UUID
    total_findings: int = Field(..., ge=0)
    passed_count: int = Field(..., ge=0)
    failed_count: int = Field(..., ge=0)
    pass_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    by_severity: dict[str, int] = Field(default_factory=dict)
    by_attack_type: dict[str, dict[str, int]] = Field(default_factory=dict)
    models: list[ModelSecuritySummary] = Field(default_factory=list)
