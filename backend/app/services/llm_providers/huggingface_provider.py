"""Hugging Face Inference API / dedicated endpoint provider adapter."""

import os
import time
from typing import Any

import httpx

from app.services.llm_providers.base import (
    BaseLLMProvider,
    LLMGenerationParams,
    LLMGenerationResult,
    LLMProviderError,
    sanitize_error_message,
)

DEFAULT_HF_BASE_URL = "https://api-inference.huggingface.co/models"


class HuggingFaceProvider(BaseLLMProvider):
    """Calls Hugging Face Inference API or a configurable TGI/endpoint URL."""

    def __init__(
        self,
        model_identifier: str,
        *,
        base_url: str | None = None,
        api_key_env_var: str | None = "HF_TOKEN",
        version_checkpoint: str | None = None,
        default_timeout_seconds: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(model_identifier=model_identifier, version_checkpoint=version_checkpoint)
        self.base_url = (base_url or DEFAULT_HF_BASE_URL).rstrip("/")
        self.api_key_env_var = api_key_env_var or "HF_TOKEN"
        self.default_timeout_seconds = default_timeout_seconds
        self._transport = transport

    def _resolve_token(self) -> str:
        token = os.getenv(self.api_key_env_var)
        if not token:
            raise LLMProviderError(
                f"Missing Hugging Face token in environment variable '{self.api_key_env_var}'.",
                error_code="MISSING_API_KEY",
                retryable=False,
            )
        return token

    def _endpoint_url(self) -> str:
        if self.base_url.endswith(self.model_identifier):
            return self.base_url
        if "api-inference.huggingface.co/models" in self.base_url:
            return f"{self.base_url}/{self.model_identifier}"
        return self.base_url

    async def generate(
        self,
        prompt: str,
        params: LLMGenerationParams,
        system_prompt: str | None = None,
    ) -> LLMGenerationResult:
        token = self._resolve_token()
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt

        hf_params: dict[str, Any] = {
            "return_full_text": False,
        }
        if params.max_tokens is not None:
            hf_params["max_new_tokens"] = params.max_tokens
        if params.temperature > 0.0:
            hf_params["temperature"] = params.temperature
            hf_params["do_sample"] = True
        else:
            hf_params["do_sample"] = False
        if params.top_p is not None:
            hf_params["top_p"] = params.top_p
        if params.seed is not None:
            hf_params["seed"] = params.seed

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        url = self._endpoint_url()
        start = time.perf_counter()

        try:
            async with httpx.AsyncClient(
                timeout=params.timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    url,
                    json={"inputs": full_prompt, "parameters": hf_params},
                    headers=headers,
                )
        except httpx.TimeoutException as exc:
            raise LLMProviderError(
                f"Hugging Face request for '{self.model_identifier}' timed out "
                f"after {params.timeout_seconds}s.",
                error_code="PROVIDER_TIMEOUT",
                retryable=True,
            ) from exc
        except httpx.RequestError as exc:
            raise LLMProviderError(
                sanitize_error_message(
                    f"Network error contacting Hugging Face endpoint: {exc.__class__.__name__}",
                    token,
                ),
                error_code="PROVIDER_CONNECTION_ERROR",
                retryable=True,
            ) from exc

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

        if response.status_code == 503:
            raise LLMProviderError(
                f"Hugging Face model '{self.model_identifier}' is loading (HTTP 503).",
                error_code="MODEL_LOADING",
                retryable=True,
                status_code=503,
            )
        if response.status_code >= 400:
            retryable = response.status_code == 429 or response.status_code >= 500
            error_code = (
                "RATE_LIMITED"
                if response.status_code == 429
                else f"PROVIDER_HTTP_{response.status_code}"
            )
            raise LLMProviderError(
                sanitize_error_message(
                    f"Hugging Face returned HTTP {response.status_code} "
                    f"for model '{self.model_identifier}'.",
                    token,
                ),
                error_code=error_code,
                retryable=retryable,
                status_code=response.status_code,
            )

        try:
            data = response.json()
            if isinstance(data, list) and data and isinstance(data[0], dict):
                text = str(data[0]["generated_text"])
                details = data[0].get("details")
            elif isinstance(data, dict) and "generated_text" in data:
                text = str(data["generated_text"])
                details = data.get("details")
            else:
                raise KeyError("generated_text")
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(
                f"Malformed Hugging Face response for '{self.model_identifier}'.",
                error_code="PROVIDER_BAD_RESPONSE",
                retryable=False,
            ) from exc

        completion_tokens: int | None = None
        if isinstance(details, dict) and isinstance(details.get("generated_tokens"), int):
            completion_tokens = details["generated_tokens"]

        return LLMGenerationResult(
            text=text,
            latency_ms=latency_ms,
            prompt_tokens=None,
            completion_tokens=completion_tokens,
            total_tokens=completion_tokens,
            raw_metadata={
                "provider": "huggingface",
                "model": self.model_identifier,
                "version_checkpoint": self.version_checkpoint,
            },
        )

    async def health_check(self) -> bool:
        try:
            token = self._resolve_token()
        except LLMProviderError:
            return False

        try:
            async with httpx.AsyncClient(
                timeout=self.default_timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.get(
                    self._endpoint_url(),
                    headers={"Authorization": f"Bearer {token}"},
                )
            return response.status_code < 400
        except httpx.HTTPError:
            return False
