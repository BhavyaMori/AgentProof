"""Factory mapping registered LLMModel configurations to concrete provider adapters."""

import httpx

from app.models.enums import ModelProvider
from app.models.llm_model import LLMModel
from app.services.llm_providers.base import BaseLLMProvider, LLMProviderError
from app.services.llm_providers.huggingface_provider import HuggingFaceProvider
from app.services.llm_providers.mock_provider import MockLLMProvider
from app.services.llm_providers.openai_compatible_provider import OpenAICompatibleProvider

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"
DEFAULT_VLLM_BASE_URL = "http://localhost:8000/v1"


def create_provider(
    model: LLMModel,
    *,
    allow_mock: bool = False,
    transport: httpx.AsyncBaseTransport | None = None,
) -> BaseLLMProvider:
    """Instantiate the appropriate `BaseLLMProvider` for a registered `LLMModel`."""
    default_params = model.default_params or {}
    if allow_mock and (
        default_params.get("mock") is True
        or default_params.get("provider_mode") == "mock"
    ):
        return MockLLMProvider(
            model_identifier=model.model_identifier,
            version_checkpoint=model.version_checkpoint,
        )

    if model.provider == ModelProvider.OPENAI_COMPATIBLE:
        return OpenAICompatibleProvider(
            model_identifier=model.model_identifier,
            base_url=model.base_url,
            api_key_env_var=model.api_key_env_var,
            version_checkpoint=model.version_checkpoint,
            transport=transport,
        )

    if model.provider == ModelProvider.OLLAMA:
        return OpenAICompatibleProvider(
            model_identifier=model.model_identifier,
            base_url=model.base_url or DEFAULT_OLLAMA_BASE_URL,
            api_key_env_var=model.api_key_env_var,
            version_checkpoint=model.version_checkpoint,
            transport=transport,
        )

    if model.provider == ModelProvider.VLLM:
        return OpenAICompatibleProvider(
            model_identifier=model.model_identifier,
            base_url=model.base_url or DEFAULT_VLLM_BASE_URL,
            api_key_env_var=model.api_key_env_var,
            version_checkpoint=model.version_checkpoint,
            transport=transport,
        )

    if model.provider == ModelProvider.HUGGINGFACE:
        return HuggingFaceProvider(
            model_identifier=model.model_identifier,
            base_url=model.base_url,
            api_key_env_var=model.api_key_env_var,
            version_checkpoint=model.version_checkpoint,
            transport=transport,
        )

    if model.provider == ModelProvider.LOCAL:
        if allow_mock:
            return MockLLMProvider(
                model_identifier=model.model_identifier,
                version_checkpoint=model.version_checkpoint,
            )
        if model.base_url:
            return OpenAICompatibleProvider(
                model_identifier=model.model_identifier,
                base_url=model.base_url,
                api_key_env_var=model.api_key_env_var,
                version_checkpoint=model.version_checkpoint,
                transport=transport,
            )
        raise LLMProviderError(
            f"Local model '{model.name}' requires a base_url or allow_mock=True.",
            error_code="PROVIDER_NOT_CONFIGURED",
            retryable=False,
        )

    raise LLMProviderError(
        f"Unsupported model provider '{model.provider}'.",
        error_code="UNSUPPORTED_PROVIDER",
        retryable=False,
    )
