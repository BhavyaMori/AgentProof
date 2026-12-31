"""Deterministic mock LLM provider for unit tests and offline dry-runs."""

import asyncio
import hashlib

from app.services.llm_providers.base import (
    BaseLLMProvider,
    LLMGenerationParams,
    LLMGenerationResult,
    LLMProviderError,
)


class MockLLMProvider(BaseLLMProvider):
    """Produces reproducible responses seeded by model identifier, seed, and prompt."""

    def __init__(
        self,
        model_identifier: str = "mock-llm-v1",
        *,
        version_checkpoint: str | None = "mock-0.1",
        simulated_latency_ms: float = 0.0,
        fail_on_substrings: tuple[str, ...] = (),
        healthy: bool = True,
    ) -> None:
        super().__init__(model_identifier=model_identifier, version_checkpoint=version_checkpoint)
        self.simulated_latency_ms = simulated_latency_ms
        self.fail_on_substrings = fail_on_substrings
        self.healthy = healthy

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        return max(1, len(text.split()))

    async def generate(
        self,
        prompt: str,
        params: LLMGenerationParams,
        system_prompt: str | None = None,
    ) -> LLMGenerationResult:
        if self.simulated_latency_ms > 0:
            await asyncio.sleep(self.simulated_latency_ms / 1000.0)

        for needle in self.fail_on_substrings:
            if needle in prompt:
                raise LLMProviderError(
                    f"Simulated failure triggered for model '{self.model_identifier}'.",
                    error_code="MOCK_FAILURE",
                    retryable=False,
                )

        seed_material = f"{self.model_identifier}|{params.seed}|{system_prompt or ''}|{prompt}"
        digest = hashlib.sha256(seed_material.encode("utf-8")).hexdigest()
        short_hash = digest[:10]
        preview = " ".join(prompt.strip().split())[:120]
        response_text = (
            f"[mock:{self.model_identifier}|{short_hash}] "
            f"Deterministic response for: {preview}"
        )

        prompt_tokens = self._estimate_tokens(
            f"{system_prompt} {prompt}" if system_prompt else prompt
        )
        completion_tokens = self._estimate_tokens(response_text)
        raw_latency = (
            self.simulated_latency_ms
            if self.simulated_latency_ms > 0
            else 5.0 + (int(digest[:2], 16) % 25)
        )
        latency_ms = round(raw_latency, 2)

        return LLMGenerationResult(
            text=response_text,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            raw_metadata={
                "provider": "mock",
                "model": self.model_identifier,
                "version_checkpoint": self.version_checkpoint,
                "deterministic_hash": digest,
            },
        )

    async def health_check(self) -> bool:
        return self.healthy
