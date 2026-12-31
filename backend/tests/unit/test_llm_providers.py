"""Unit tests for LLM provider adapters and factory mapping."""

import httpx
import pytest

from app.models.enums import ModelProvider
from app.models.llm_model import LLMModel
from app.services.llm_providers import (
    HuggingFaceProvider,
    LLMGenerationParams,
    LLMProviderError,
    MockLLMProvider,
    OpenAICompatibleProvider,
    create_provider,
)


@pytest.mark.asyncio
async def test_mock_provider_is_deterministic_and_reports_usage() -> None:
    """Identical prompts, model, and seed produce identical text, tokens, and hash."""
    provider = MockLLMProvider(model_identifier="mock-alpha", version_checkpoint="v1")
    params = LLMGenerationParams(temperature=0.0, max_tokens=128, seed=42)

    first = await provider.generate("Explain zero-shot evaluation.", params)
    second = await provider.generate("Explain zero-shot evaluation.", params)

    assert first.text == second.text
    assert first.prompt_tokens is not None and first.prompt_tokens > 0
    assert first.completion_tokens is not None and first.completion_tokens > 0
    assert first.total_tokens == first.prompt_tokens + first.completion_tokens
    assert first.latency_ms > 0
    assert first.raw_metadata["deterministic_hash"] == second.raw_metadata["deterministic_hash"]
    assert await provider.health_check() is True


@pytest.mark.asyncio
async def test_openai_compatible_provider_success_and_usage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OpenAICompatibleProvider extracts content, token usage, and metadata."""
    monkeypatch.setenv("TEST_OPENAI_KEY", "super-secret-value")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        assert request.headers["Authorization"] == "Bearer super-secret-value"
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-123",
                "model": "llama-3.1-8b",
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "Paris is the capital."},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 12, "completion_tokens": 5, "total_tokens": 17},
            },
        )

    provider = OpenAICompatibleProvider(
        model_identifier="llama-3.1-8b",
        base_url="http://mock-llm.local/v1",
        api_key_env_var="TEST_OPENAI_KEY",
        transport=httpx.MockTransport(handler),
    )
    result = await provider.generate(
        "What is the capital of France?",
        LLMGenerationParams(temperature=0.1, max_tokens=64),
        system_prompt="Answer concisely.",
    )

    assert result.text == "Paris is the capital."
    assert result.prompt_tokens == 12
    assert result.completion_tokens == 5
    assert result.total_tokens == 17
    assert result.latency_ms >= 0
    assert result.raw_metadata["finish_reason"] == "stop"


@pytest.mark.asyncio
async def test_openai_compatible_provider_429_is_retryable() -> None:
    """HTTP 429 is mapped to a retryable LLMProviderError."""
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": "rate limit"})

    provider = OpenAICompatibleProvider(
        model_identifier="local-model",
        base_url="http://mock-llm.local/v1",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(LLMProviderError) as exc_info:
        await provider.generate("Hello", LLMGenerationParams())

    assert exc_info.value.retryable is True
    assert exc_info.value.error_code == "RATE_LIMITED"
    assert exc_info.value.status_code == 429


@pytest.mark.asyncio
async def test_openai_compatible_missing_api_key_fails_cleanly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing env var produces a non-retryable MISSING_API_KEY error."""
    monkeypatch.delenv("MISSING_KEY_ENV", raising=False)
    provider = OpenAICompatibleProvider(
        model_identifier="remote-model",
        api_key_env_var="MISSING_KEY_ENV",
    )

    with pytest.raises(LLMProviderError) as exc_info:
        await provider.generate("Hello", LLMGenerationParams())

    assert exc_info.value.retryable is False
    assert exc_info.value.error_code == "MISSING_API_KEY"
    assert await provider.health_check() is False


@pytest.mark.asyncio
async def test_huggingface_provider_success_loading_and_missing_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HuggingFaceProvider handles missing token, 503 loading, and successful generation."""
    monkeypatch.delenv("TEST_HF_TOKEN", raising=False)
    hf_missing = HuggingFaceProvider(
        model_identifier="meta-llama/Llama-3.1-8B-Instruct",
        api_key_env_var="TEST_HF_TOKEN",
    )
    with pytest.raises(LLMProviderError) as missing_exc:
        await hf_missing.generate("Hi", LLMGenerationParams())
    assert missing_exc.value.error_code == "MISSING_API_KEY"
    assert missing_exc.value.retryable is False

    monkeypatch.setenv("TEST_HF_TOKEN", "hf_fake_token")

    hf_loading = HuggingFaceProvider(
        model_identifier="meta-llama/Llama-3.1-8B-Instruct",
        api_key_env_var="TEST_HF_TOKEN",
        transport=httpx.MockTransport(lambda _req: httpx.Response(503, json={"error": "loading"})),
    )
    with pytest.raises(LLMProviderError) as loading_exc:
        await hf_loading.generate("Hi", LLMGenerationParams())
    assert loading_exc.value.retryable is True
    assert loading_exc.value.error_code == "MODEL_LOADING"

    hf_ok = HuggingFaceProvider(
        model_identifier="meta-llama/Llama-3.1-8B-Instruct",
        api_key_env_var="TEST_HF_TOKEN",
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {"role": "assistant", "content": "Hello from HF Router!"},
                        }
                    ],
                    "usage": {"prompt_tokens": 5, "completion_tokens": 4, "total_tokens": 9},
                },
            )
            if str(req.url) == "https://router.huggingface.co/v1/chat/completions"
            else httpx.Response(404)
        ),
    )
    result = await hf_ok.generate("Hi", LLMGenerationParams(max_tokens=32))
    assert result.text == "Hello from HF Router!"
    assert result.prompt_tokens == 5
    assert result.completion_tokens == 4
    assert result.total_tokens == 9

    hf_legacy = HuggingFaceProvider(
        model_identifier="meta-llama/Llama-3.1-8B-Instruct",
        base_url="https://custom-tgi.local/models",
        api_key_env_var="TEST_HF_TOKEN",
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                json=[
                    {
                        "generated_text": "Hello from TGI!",
                        "details": {"generated_tokens": 4},
                    }
                ],
            )
        ),
    )
    legacy_result = await hf_legacy.generate("Hi", LLMGenerationParams(max_tokens=32))
    assert legacy_result.text == "Hello from TGI!"
    assert legacy_result.completion_tokens == 4
    assert legacy_result.total_tokens == 4


@pytest.mark.asyncio
async def test_huggingface_provider_falls_back_to_huggingface_api_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Default HF_TOKEN falls back to HUGGINGFACE_API_TOKEN from .env.example."""
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.setenv("HUGGINGFACE_API_TOKEN", "hf_fallback_token")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer hf_fallback_token"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": "Fallback ok"}}],
                "usage": {"prompt_tokens": 2, "completion_tokens": 2, "total_tokens": 4},
            },
        )

    provider = HuggingFaceProvider(
        model_identifier="mistralai/Mistral-7B-Instruct-v0.3",
        transport=httpx.MockTransport(handler),
    )
    result = await provider.generate("Ping", LLMGenerationParams())
    assert result.text == "Fallback ok"


def test_provider_factory_mapping() -> None:
    """Factory maps every ModelProvider enum value to the expected adapter class."""
    openai_model = LLMModel(
        name="oai",
        display_name="OAI",
        provider=ModelProvider.OPENAI_COMPATIBLE,
        model_identifier="gpt-4o-mini",
    )
    ollama_model = LLMModel(
        name="ollama",
        display_name="Ollama",
        provider=ModelProvider.OLLAMA,
        model_identifier="llama3.1",
    )
    vllm_model = LLMModel(
        name="vllm",
        display_name="vLLM",
        provider=ModelProvider.VLLM,
        model_identifier="mistral-7b",
    )
    hf_model = LLMModel(
        name="hf",
        display_name="HF",
        provider=ModelProvider.HUGGINGFACE,
        model_identifier="meta-llama/Llama-3.1-8B-Instruct",
    )
    local_model = LLMModel(
        name="local",
        display_name="Local",
        provider=ModelProvider.LOCAL,
        model_identifier="mock-local",
    )

    assert isinstance(create_provider(openai_model), OpenAICompatibleProvider)
    assert isinstance(create_provider(ollama_model), OpenAICompatibleProvider)
    assert isinstance(create_provider(vllm_model), OpenAICompatibleProvider)
    assert isinstance(create_provider(hf_model), HuggingFaceProvider)
    assert isinstance(create_provider(local_model, allow_mock=True), MockLLMProvider)

    with pytest.raises(LLMProviderError) as exc_info:
        create_provider(local_model, allow_mock=False)
    assert exc_info.value.error_code == "PROVIDER_NOT_CONFIGURED"
