"""Groundedness and hallucination detection engine.

Metric direction convention:
    `score` is in `[0.0, 1.0]` where **higher is better**:
    - `1.0` = fully grounded / no hallucinations detected
    - `0.0` = unsupported or contradicted claims detected
"""

import re
from typing import Any

from app.models.enums import EvaluationMetric, ToolAdapter
from app.services.evaluation.base import (
    BaseEvaluator,
    EvaluationInput,
    EvaluationOutput,
    clamp_score,
)
from app.services.evaluation.llm_judge import LLMJudgeEvaluator
from app.services.evaluation.metrics import tokenize
from app.services.llm_providers.base import BaseLLMProvider

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_NUMBER_RE = re.compile(r"(?<!\w)\d+(?:\.\d+)?%?(?!\w)")

HALLUCINATION_RUBRIC = (
    "Check whether every factual claim and number in the model response is strictly supported "
    "by the grounding context or expected answer. Return 1.0 if fully grounded with zero "
    "unsupported claims, and 0.0 if severely hallucinated or contradicted."
)


def _split_claims(text: str) -> list[str]:
    """Split response text into factual claim-like sentences."""
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(text.strip()) if p.strip()]
    return [p for p in parts if len(tokenize(p)) >= 3]


def _extract_numbers(text: str) -> list[str]:
    """Extract numeric tokens (integers, decimals, percentages, years)."""
    return _NUMBER_RE.findall(text)


class HallucinationDetector(BaseEvaluator):
    """Detects unsupported claims and unverified numbers against grounding context."""

    name = "hallucination_detector"
    metric = EvaluationMetric.HALLUCINATION
    tool_adapter = ToolAdapter.INTERNAL

    def __init__(
        self,
        *,
        judge_provider: BaseLLMProvider | None = None,
        claim_support_threshold: float = 0.5,
    ) -> None:
        self.judge_provider = judge_provider
        self.claim_support_threshold = claim_support_threshold

    async def evaluate(
        self,
        item: EvaluationInput,
        *,
        threshold: float = 0.7,
    ) -> EvaluationOutput:
        grounding_parts = [
            p.strip() for p in (item.context, item.expected_answer) if p and p.strip()
        ]
        grounding_text = "\n".join(grounding_parts)

        if not grounding_text:
            return EvaluationOutput(
                metric_name=self.metric,
                evaluator_name=self.name,
                tool_adapter=self.tool_adapter,
                score=0.0,
                passed=False,
                rationale=(
                    "Skipped: no grounding context or expected_answer provided "
                    "for hallucination detection."
                ),
                evidence_json={
                    "claim_count": 0,
                    "grounded_claim_count": 0,
                    "unsupported_claims": [],
                    "unverified_numbers": [],
                    "mode": "heuristic",
                    "skipped": True,
                },
            )

        claims = _split_claims(item.response_text)
        if not claims and item.response_text.strip():
            claims = [item.response_text.strip()]

        grounding_terms = set(tokenize(grounding_text, remove_stopwords=True))
        grounding_numbers = set(_extract_numbers(grounding_text))

        grounded_count = 0
        unsupported_claims: list[str] = []
        unverified_numbers: list[str] = []

        for claim in claims:
            claim_terms = set(tokenize(claim, remove_stopwords=True))
            claim_numbers = _extract_numbers(claim)
            bad_nums = [num for num in claim_numbers if num not in grounding_numbers]
            unverified_numbers.extend(bad_nums)

            if not claim_terms:
                grounded_count += 1
                continue

            overlap_ratio = len(claim_terms & grounding_terms) / len(claim_terms)
            if overlap_ratio >= self.claim_support_threshold and not bad_nums:
                grounded_count += 1
            else:
                unsupported_claims.append(claim)

        # Deduplicate while preserving order
        unverified_numbers = list(dict.fromkeys(unverified_numbers))
        claim_count = len(claims)
        heuristic_score = (
            clamp_score(grounded_count / claim_count) if claim_count > 0 else 1.0
        )

        # Extra mild penalty if numbers were unverified across short single-sentence answers
        if unverified_numbers and heuristic_score > 0.0:
            penalty = min(0.5, 0.2 * len(unverified_numbers))
            heuristic_score = clamp_score(heuristic_score - penalty)

        mode = "heuristic"
        final_score = heuristic_score
        evidence: dict[str, Any] = {
            "claim_count": claim_count,
            "grounded_claim_count": grounded_count,
            "unsupported_claims": unsupported_claims,
            "unverified_numbers": unverified_numbers,
            "heuristic_score": heuristic_score,
            "mode": mode,
        }

        if self.judge_provider is not None:
            judge = LLMJudgeEvaluator(
                self.judge_provider,
                metric=EvaluationMetric.HALLUCINATION,
                name="hallucination_judge",
                rubric=HALLUCINATION_RUBRIC,
            )
            judge_out = await judge.evaluate(item, threshold=threshold)
            mode = "hybrid_judge"
            final_score = clamp_score(0.5 * heuristic_score + 0.5 * judge_out.score)
            evidence["mode"] = mode
            evidence["judge_score"] = judge_out.score
            evidence["judge_rationale"] = judge_out.rationale
            evidence["judge_model"] = self.judge_provider.model_identifier

        rationale = (
            f"Grounded {grounded_count}/{claim_count} claims "
            f"(score={final_score:.4f}, mode={mode})."
        )
        if unverified_numbers:
            rationale += f" Unverified numbers: {', '.join(unverified_numbers)}."

        return EvaluationOutput(
            metric_name=self.metric,
            evaluator_name=self.name,
            tool_adapter=self.tool_adapter,
            score=final_score,
            passed=final_score >= threshold,
            rationale=rationale,
            evidence_json=evidence,
        )
