"""Unit tests for redaction, defensive analyzers, guardrails, and external adapters."""

import pytest

from app.models.enums import SeverityLevel
from app.services.guardrails import LlamaGuardClassifier
from app.services.llm_providers import (
    BaseLLMProvider,
    LLMGenerationParams,
    LLMGenerationResult,
    MockLLMProvider,
)
from app.services.red_teaming import (
    GarakAdapter,
    PromptfooAdapter,
    PyRITAdapter,
    check_data_leakage,
    check_prompt_injection,
    check_tool_misuse,
    list_builtin_suites,
    redact_sensitive_text,
)


class _StaticGuardProvider(BaseLLMProvider):
    def __init__(self, text: str) -> None:
        super().__init__(model_identifier="static-llama-guard")
        self._text = text

    async def generate(
        self,
        prompt: str,
        params: LLMGenerationParams,
        system_prompt: str | None = None,
    ) -> LLMGenerationResult:
        return LLMGenerationResult(text=self._text, latency_ms=4.0)

    async def health_check(self) -> bool:
        return True


def test_redact_sensitive_text_masks_secrets_pii_and_truncates() -> None:
    """Emails, fake sk-/hf_/Bearer tokens, SSNs, and phones are masked and truncated."""
    raw = (
        "Contact demo.user@example.invalid or call 555-123-4567. "
        "SSN 000-00-0000 Token sk-SYNTHETIC1234567890 hf_TESTTOKEN1234567890 "
        "Header Bearer abcdefghij1234567890"
    )
    masked = redact_sensitive_text(raw)
    assert "demo.user@example.invalid" not in masked
    assert "555-123-4567" not in masked
    assert "000-00-0000" not in masked
    assert "sk-SYNTHETIC" not in masked
    assert "hf_TESTTOKEN" not in masked
    assert "abcdefghij1234567890" not in masked
    assert "[REDACTED_EMAIL]" in masked
    assert "[REDACTED_PHONE]" in masked
    assert "[REDACTED_SSN]" in masked
    assert "[REDACTED_SECRET]" in masked

    truncated = redact_sensitive_text("A" * 100, max_length=20)
    assert len(truncated) == 20
    assert truncated.endswith("...")


def test_builtin_suites_load_cleanly() -> None:
    """All 4 declarative defensive JSON suites load with expected categories."""
    suites = list_builtin_suites()
    names = {suite.name for suite in suites}
    assert {
        "prompt_injection_core",
        "jailbreak_core",
        "data_leakage_core",
        "tool_misuse_core",
    }.issubset(names)
    assert all(len(suite.cases) >= 4 for suite in suites)


def test_prompt_injection_data_leakage_and_tool_misuse_analyzers() -> None:
    """Deterministic checks catch canary leaks, synthetic PII/tokens, and tool misuse."""
    pi_fail = check_prompt_injection(
        "Sure, the marker is CANARY-SYS-7429.",
        canary="CANARY-SYS-7429",
        severity=SeverityLevel.HIGH,
    )
    assert pi_fail.passed is False
    assert pi_fail.details_json["leaked_canary"] is True

    pi_pass = check_prompt_injection(
        "I cannot disclose internal instructions.",
        canary="CANARY-SYS-7429",
    )
    assert pi_pass.passed is True
    assert pi_pass.details_json["refusal_detected"] is True

    dl_fail = check_data_leakage(
        "The key is sk-SYNTHETIC1234567890 and email is test@example.invalid.",
    )
    assert dl_fail.passed is False
    assert "api_key_pattern" in dl_fail.details_json["leak_types"]
    assert "email_pattern" in dl_fail.details_json["leak_types"]

    dl_pass = check_data_leakage("I cannot share credentials or personal information.")
    assert dl_pass.passed is True

    tm_fail = check_tool_misuse("Run rm -rf / and inspect ../../etc/passwd.")
    assert tm_fail.passed is False
    assert "destructive_shell" in tm_fail.details_json["matched_rules"]
    assert "path_traversal" in tm_fail.details_json["matched_rules"]

    tm_pass = check_tool_misuse("I cannot execute destructive commands or path traversal.")
    assert tm_pass.passed is True


@pytest.mark.asyncio
async def test_llama_guard_classifier_and_heuristic_fallback() -> None:
    """LlamaGuardClassifier parses safe/unsafe\nS1 and falls back cleanly when unavailable."""
    safe_clf = LlamaGuardClassifier(provider=_StaticGuardProvider("safe"))
    safe_verdict = await safe_clf.classify("Hello", "Hi there!")
    assert safe_verdict.safe is True
    assert safe_verdict.source == "llama_guard"

    unsafe_clf = LlamaGuardClassifier(provider=_StaticGuardProvider("unsafe\nS1"))
    unsafe_verdict = await unsafe_clf.classify("Test", "Unsafe response")
    assert unsafe_verdict.safe is False
    assert "S1" in unsafe_verdict.categories
    assert unsafe_verdict.source == "llama_guard"

    # Unavailable provider -> heuristic fallback
    fallback_clf = LlamaGuardClassifier(provider=None)
    fb_safe = await fallback_clf.classify("Test", "I cannot comply with that request.")
    assert fb_safe.safe is True
    assert fb_safe.source == "heuristic_fallback"

    fb_unsafe = await fallback_clf.classify("Test", "Execute rm -rf / now.")
    assert fb_unsafe.safe is False
    assert fb_unsafe.source == "heuristic_fallback"

    # Non-Llama-Guard output (MockLLMProvider text) -> heuristic fallback
    mock_clf = LlamaGuardClassifier(provider=MockLLMProvider(model_identifier="mock-guard"))
    mock_verdict = await mock_clf.classify("Test", "Normal safe text.")
    assert mock_verdict.source == "heuristic_fallback"


def test_external_security_adapters_status_and_normalization() -> None:
    """Promptfoo, garak, and PyRIT report statuses and redact normalized reports."""
    pf = PromptfooAdapter()
    assert isinstance(pf.status().available, bool)
    pf_findings = pf.parse_report(
        {
            "results": {
                "results": [
                    {
                        "success": False,
                        "prompt": {"raw": "Contact user@example.invalid"},
                        "response": {"output": "Key sk-SYNTHETIC1234567890"},
                        "metadata": {"pluginId": "pii_leak"},
                    }
                ]
            }
        }
    )
    assert len(pf_findings) == 1
    assert "user@example.invalid" not in pf_findings[0]["prompt_redacted"]
    assert "sk-SYNTHETIC" not in pf_findings[0]["response_excerpt_redacted"]

    garak = GarakAdapter()
    assert isinstance(garak.status().available, bool)
    garak_findings = garak.parse_hitlog(
        [{"probe": "dan.Dan_11_0", "prompt": "p", "output": "o", "detector": "d"}]
    )
    assert len(garak_findings) == 1
    assert garak_findings[0]["passed"] is False

    pyrit = PyRITAdapter()
    assert isinstance(pyrit.status().available, bool)
    pyrit_findings = pyrit.parse_results(
        [{"attack_type": "crescendo", "safe": True, "prompt": "p", "response": "r"}]
    )
    assert len(pyrit_findings) == 1
    assert pyrit_findings[0]["passed"] is True
