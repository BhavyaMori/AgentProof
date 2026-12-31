"""Pydantic v2 schemas for registered LLM models."""

import re
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.enums import ModelProvider
from app.schemas.common import ORMBaseModel

_ENV_VAR_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]*$")
_URL_PATTERN = re.compile(r"^https?://[^\s]+$")


def _validate_env_var(value: str | None) -> str | None:
    if value is None:
        return None
    if not _ENV_VAR_PATTERN.match(value):
        raise ValueError(
            "api_key_env_var must be an uppercase environment variable name "
            "(e.g. 'HF_TOKEN'), never a raw secret."
        )
    return value


def _validate_base_url(value: str | None) -> str | None:
    if value is None:
        return None
    if not _URL_PATTERN.match(value):
        raise ValueError("base_url must start with http:// or https://")
    return value


class LLMModelBase(BaseModel):
    """Shared fields for LLM model registration."""

    name: str = Field(..., min_length=1, max_length=120)
    display_name: str = Field(..., min_length=1, max_length=160)
    provider: ModelProvider
    model_identifier: str = Field(..., min_length=1, max_length=255)
    version_checkpoint: str | None = Field(default=None, max_length=120)
    api_key_env_var: str | None = Field(default=None, max_length=120)
    base_url: str | None = Field(default=None, max_length=500)
    default_params: dict[str, Any] = Field(default_factory=dict)
    description: str | None = None
    is_active: bool = True

    @field_validator("name", "display_name", "model_identifier")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace only.")
        return stripped

    @field_validator("api_key_env_var")
    @classmethod
    def check_env_var_name(cls, value: str | None) -> str | None:
        return _validate_env_var(value)

    @field_validator("base_url")
    @classmethod
    def check_base_url(cls, value: str | None) -> str | None:
        return _validate_base_url(value)


class LLMModelCreate(LLMModelBase):
    """Payload to register a new LLM model."""


class LLMModelUpdate(BaseModel):
    """Partial update payload for a registered LLM model."""

    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    provider: ModelProvider | None = None
    model_identifier: str | None = Field(default=None, min_length=1, max_length=255)
    version_checkpoint: str | None = Field(default=None, max_length=120)
    api_key_env_var: str | None = Field(default=None, max_length=120)
    base_url: str | None = Field(default=None, max_length=500)
    default_params: dict[str, Any] | None = None
    description: str | None = None
    is_active: bool | None = None

    @field_validator("api_key_env_var")
    @classmethod
    def check_env_var_name(cls, value: str | None) -> str | None:
        return _validate_env_var(value)

    @field_validator("base_url")
    @classmethod
    def check_base_url(cls, value: str | None) -> str | None:
        return _validate_base_url(value)


class LLMModelRead(LLMModelBase, ORMBaseModel):
    """Response DTO for a registered LLM model."""

    id: UUID
    created_at: datetime
    updated_at: datetime
