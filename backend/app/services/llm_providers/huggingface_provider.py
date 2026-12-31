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

DEFAULT_HF_BASE_URL = "https://router.huggingface.co/v1"
FALLBACK_HF_TOKEN_ENV_VAR = "HUGGINGFACE_API_TOKEN"


class HuggingFaceProvider(BaseLLMProvider):
    """Calls Hugging Face Router (OpenAI-compatible) or a configurable TGI/endpoint URL."""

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
        if not token and self.api_key_env_var == "HF_TOKEN":
            token = os.getenv(FALLBACK_HF_TOKEN_ENV_VAR)
        if not token:
            raise LLMProviderError(
                f"Missing Hugging Face token in environment variable '{self.api_key_env_var}'.",
                error_code="MISSING_API_KEY",
                retryable=False,
            )
        return token

    def _is_chat_router_url(self) -> bool:
        return self.base_url.endswith("/v1") or self.base_url.endswith("/chat/completions")

    def _endpoint_url(self) -> str:
        if self._is_chat_router_url():
            if self.base_url.endswith("/chat/completions"):
                return self.base_url
            return f"{self.base_url}/chat/completions"
        if self.base_url.endswith(self.model_identifier):
            return self.base_url
        if "api-inference.huggingface.co/models" in self.base_url:
            return f"{self.base_url}/{self.model_identifier}"
        if "router.huggingface.co/hf-inference/models" in self.base_url:
            return f"{self.base_url}/{self.model_identifier}"
        return self.base_url

    def _build_payload(
        self,
        prompt: str,
        params: LLMGenerationParams,
        system_prompt: str | None = None,
    ) -> dict[str, Any]:
        if self._is_chat_router_url():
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
            return payload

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
        return {"inputs": full_prompt, "parameters": hf_params}

    async def generate(
        self,
        prompt: str,
        params: LLMGenerationParams,
        system_prompt: str | None = None,
    ) -> LLMGenerationResult:
        token = self._resolve_token()
        payload = self._build_payload(prompt, params, system_prompt=system_prompt)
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
                    json=payload,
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
            raise LLMProviderError(
                sanitize_error_message(
                    f"Hugging Face returned HTTP {response.status_code} "
                    f"for model '{self.model_identifier}'.{reason}",
                    token,
                ),
                error_code=error_code,
                retryable=retryable,
                status_code=response.status_code,
            )

        prompt_tokens: int | None = None
        completion_tokens: int | None = None
        total_tokens: int | None = None

        try:
            data = response.json()
            if self._is_chat_router_url():
                choice = data["choices"][0]
                text = str(choice["message"]["content"])
                usage = data.get("usage")
                if isinstance(usage, dict):
                    prompt_tokens = usage.get("prompt_tokens")
                    completion_tokens = usage.get("completion_tokens")
                    total_tokens = usage.get("total_tokens")
            elif isinstance(data, list) and data and isinstance(data[0], dict):
                text = str(data[0]["generated_text"])
                details = data[0].get("details")
                if isinstance(details, dict) and isinstance(details.get("generated_tokens"), int):
                    completion_tokens = details["generated_tokens"]
                    total_tokens = completion_tokens
            elif isinstance(data, dict) and "generated_text" in data:
                text = str(data["generated_text"])
                details = data.get("details")
                if isinstance(details, dict) and isinstance(details.get("generated_tokens"), int):
                    completion_tokens = details["generated_tokens"]
                    total_tokens = completion_tokens
            else:
                raise KeyError("generated_text")
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(
                f"Malformed Hugging Face response for '{self.model_identifier}'.",
                error_code="PROVIDER_BAD_RESPONSE",
                retryable=False,
            ) from exc

        return LLMGenerationResult(
            text=text,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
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

        health_url = (
            f"{self.base_url.removesuffix('/chat/completions')}/models"
            if self._is_chat_router_url()
            else self._endpoint_url()
        )
        try:
            async with httpx.AsyncClient(
                timeout=self.default_timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.get(
                    health_url,
                    headers={"Authorization": f"Bearer {token}"},
                )
            return response.status_code < 400
        except httpx.HTTPError:
            return False
