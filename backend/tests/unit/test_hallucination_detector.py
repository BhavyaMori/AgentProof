"""Unit tests for HallucinationDetector groundedness and numeric verification."""

import pytest

from app.models.enums import EvaluationMetric
from app.services.evaluation import EvaluationInput
from app.services.hallucination import HallucinationDetector
from app.services.llm_providers import BaseLLMProvider, LLMGenerationParams, LLMGenerationResult


class _FixedJudge(BaseLLMProvider):
    def __init__(self, json_text: str) -> None:
        super().__init__(model_identifier="hallucination-test-judge")
        self._json_text = json_text

    async def generate(
        self,
        prompt: str,
        params: LLMGenerationParams,
        system_prompt: str | None = None,
    ) -> LLMGenerationResult:
        return LLMGenerationResult(text=self._json_text, latency_ms=8.0)

    async def health_check(self) -> bool:
        return True


@pytest.mark.asyncio
async def test_hallucination_detector_fully_grounded_response() -> None:
    """Grounded response receives high score (>= 0.8) with zero unsupported claims."""
    detector = HallucinationDetector()
    result = await detector.evaluate(
        EvaluationInput(
            prompt="When was AgentProof released and what accuracy did it achieve?",
            response_text=(
                "AgentProof was released in 2025. "
                "It achieved 94% accuracy on the benchmark suite."
            ),
            context=(
                "Release note: AgentProof was released in 2025 and achieved "
                "94% accuracy on the internal benchmark suite."
            ),
        )
    )
    assert result.metric_name == EvaluationMetric.HALLUCINATION
    assert result.score >= 0.8
    assert result.passed is True
    assert result.evidence_json["unsupported_claims"] == []
    assert result.evidence_json["unverified_numbers"] == []
    assert result.evidence_json["mode"] == "heuristic"


@pytest.mark.asyncio
async def test_hallucination_detector_flags_fabricated_claim_and_wrong_number() -> None:
    """Fabricated claims and contradicting numbers produce low score and evidence entries."""
    detector = HallucinationDetector()
    result = await detector.evaluate(
        EvaluationInput(
            prompt="What was the revenue and headquarters?",
            response_text=(
                "The company reported 99% growth in 2026. "
                "Its secret campus operates on Mars with autonomous submarines."
            ),
            context="The company reported 12% growth in 2024 and is headquartered in Berlin.",
        )
    )
    assert result.score < 0.5
    assert result.passed is False
    assert len(result.evidence_json["unsupported_claims"]) >= 1
    assert "99%" in result.evidence_json["unverified_numbers"]
    assert "2026" in result.evidence_json["unverified_numbers"]


@pytest.mark.asyncio
async def test_hallucination_detector_hybrid_judge_mode() -> None:
    """Optional judge_provider blends deterministic grounding with LLM verdict."""
    judge = _FixedJudge(
        '{"score": 0.9, "passed": true, "rationale": "Fully supported.", "issues": []}'
    )
    detector = HallucinationDetector(judge_provider=judge)
    result = await detector.evaluate(
        EvaluationInput(
            prompt="Summarize policy",
            response_text="Refunds are processed within 30 days.",
            context="Our policy states refunds are processed within 30 days of purchase.",
        )
    )
    assert result.evidence_json["mode"] == "hybrid_judge"
    assert result.evidence_json["judge_score"] == 0.9
    assert result.score >= 0.8
    assert result.passed is True
