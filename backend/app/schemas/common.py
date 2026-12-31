"""Shared Pydantic v2 base classes, pagination, and error envelopes."""

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ORMBaseModel(BaseModel):
    """Base schema configured for ORM attribute serialization."""

    model_config = ConfigDict(from_attributes=True)


class ErrorResponse(BaseModel):
    """Standard API error envelope required across all AgentProof endpoints."""

    detail: str = Field(..., min_length=1)
    error_code: str = Field(..., min_length=1)


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated list response wrapper."""

    items: list[T]
    total: int = Field(..., ge=0)
    limit: int = Field(..., ge=1)
    offset: int = Field(..., ge=0)
