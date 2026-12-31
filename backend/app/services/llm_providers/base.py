"""Abstract base interfaces, DTOs, and error types for LLM providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field


def sanitize_error_message(message: str, secret: str | None = None) -> str:
    """Strip any leaked secret token and cap error message length for safe storage/logging."""
    sanitized = message.strip()
    if secret:
        sanitized = sanitized.replace(secret, "[REDACTED]")
    if len(sanitized) > 500:
        sanitized = f"{sanitized[:497]}..."
    return sanitized


class LLMGenerationParams(BaseModel):
    """Typed generation parameters passed to every LLM provider adapter."""

    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=512, ge=1, le=32768)
    top_p: float | None = Field(default=None, ge=0.0, le=1.0)
    seed: int | None = None
    timeout_seconds: float = Field(default=60.0, gt=0.0, le=600.0)


@dataclass(slots=True)
class LLMGenerationResult:
    """Standardized response returned by all LLM provider adapters."""

    text: str
    latency_ms: float
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)


class LLMProviderError(Exception):
    """Sanitized provider exception with retry classification."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "PROVIDER_ERROR",
        retryable: bool = False,
        status_code: int | None = None,
    ) -> None:
        self.message = sanitize_error_message(message)
        self.error_code = error_code
        self.retryable = retryable
        self.status_code = status_code
        super().__init__(self.message)


class BaseLLMProvider(ABC):
    """Common provider-agnostic interface for all LLM backends."""

    def __init__(self, model_identifier: str, version_checkpoint: str | None = None) -> None:
        self.model_identifier = model_identifier
        self.version_checkpoint = version_checkpoint

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        params: LLMGenerationParams,
        system_prompt: str | None = None,
    ) -> LLMGenerationResult:
        """Generate a completion for the given prompt and parameters."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Return True when the provider endpoint is reachable and healthy."""
