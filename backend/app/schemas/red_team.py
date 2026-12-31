"""Pydantic v2 schemas for red-team suites and redacted findings."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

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
