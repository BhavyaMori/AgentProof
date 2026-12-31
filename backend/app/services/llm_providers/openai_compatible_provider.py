"""OpenAI-compatible chat completions provider (vLLM, Ollama /v1, LiteLLM, LM Studio, APIs)."""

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

DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"


class OpenAICompatibleProvider(BaseLLMProvider):
    """Calls `{base_url}/chat/completions` using `httpx.AsyncClient`."""

    def __init__(
        self,
        model_identifier: str,
        *,
        base_url: str | None = None,
        api_key_env_var: str | None = None,
        version_checkpoint: str | None = None,
        default_timeout_seconds: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(model_identifier=model_identifier, version_checkpoint=version_checkpoint)
        self.base_url = (base_url or DEFAULT_OPENAI_BASE_URL).rstrip("/")
        self.api_key_env_var = api_key_env_var
        self.default_timeout_seconds = default_timeout_seconds
        self._transport = transport

    def _resolve_api_key(self) -> str | None:
        if not self.api_key_env_var:
            return None
        api_key = os.getenv(self.api_key_env_var)
        if not api_key:
            raise LLMProviderError(
                f"Missing API key in environment variable '{self.api_key_env_var}'.",
                error_code="MISSING_API_KEY",
                retryable=False,
            )
        return api_key

    def _build_headers(self, api_key: str | None) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return headers

    async def generate(
        self,
        prompt: str,
        params: LLMGenerationParams,
        system_prompt: str | None = None,
    ) -> LLMGenerationResult:
        api_key = self._resolve_api_key()
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": self.model_identifier,
            "messages": messages,
            "temperature": params.temperature,
        }
        if params.max_tokens is not None:
            payload["max_tokens"] = params.max_tokens
        if params.top_p is not None:
            payload["top_p"] = params.top_p
        if params.seed is not None:
            payload["seed"] = params.seed

        url = f"{self.base_url}/chat/completions"
        start = time.perf_counter()

        try:
            async with httpx.AsyncClient(
                timeout=params.timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    url,
                    json=payload,
                    headers=self._build_headers(api_key),
                )
        except httpx.TimeoutException as exc:
            raise LLMProviderError(
                f"Request to '{self.model_identifier}' timed out after {params.timeout_seconds}s.",
                error_code="PROVIDER_TIMEOUT",
                retryable=True,
            ) from exc
        except httpx.RequestError as exc:
            raise LLMProviderError(
                sanitize_error_message(
                    f"Network error contacting '{self.base_url}': {exc.__class__.__name__}",
                    api_key,
                ),
                error_code="PROVIDER_CONNECTION_ERROR",
                retryable=True,
            ) from exc

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

        if response.status_code >= 400:
            retryable = response.status_code == 429 or response.status_code >= 500
            error_code = (
                "RATE_LIMITED"
                if response.status_code == 429
                else f"PROVIDER_HTTP_{response.status_code}"
            )
            reason = ""
            try:
                err_body = response.json()
                if isinstance(err_body, dict):
                    raw_err = err_body.get("error")
                    if isinstance(raw_err, dict):
                        raw_err = raw_err.get("message") or raw_err.get("code")
                    if raw_err:
                        reason = f" Detail: {str(raw_err)[:240]}"
            except ValueError:
                pass
            detail = sanitize_error_message(
                f"Provider returned HTTP {response.status_code} "
                f"for model '{self.model_identifier}'.{reason}",
                api_key,
            )
            raise LLMProviderError(
                detail,
                error_code=error_code,
                retryable=retryable,
                status_code=response.status_code,
            )

        try:
            data = response.json()
            choice = data["choices"][0]
            text = choice["message"]["content"]
            if not isinstance(text, str):
                text = str(text)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(
                f"Malformed response payload from provider for '{self.model_identifier}'.",
                error_code="PROVIDER_BAD_RESPONSE",
                retryable=False,
            ) from exc

        usage = data.get("usage") if isinstance(data, dict) else None
        prompt_tokens = usage.get("prompt_tokens") if isinstance(usage, dict) else None
        completion_tokens = usage.get("completion_tokens") if isinstance(usage, dict) else None
        total_tokens = usage.get("total_tokens") if isinstance(usage, dict) else None

        return LLMGenerationResult(
            text=text,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            raw_metadata={
                "provider": "openai_compatible",
                "model": data.get("model", self.model_identifier),
                "finish_reason": choice.get("finish_reason"),
                "response_id": data.get("id"),
            },
        )

    async def health_check(self) -> bool:
        try:
            api_key = self._resolve_api_key()
        except LLMProviderError:
            return False

        try:
            async with httpx.AsyncClient(
                timeout=self.default_timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.get(
                    f"{self.base_url}/models",
                    headers=self._build_headers(api_key),
                )
            return response.status_code < 400
        except httpx.HTTPError:
            return False
