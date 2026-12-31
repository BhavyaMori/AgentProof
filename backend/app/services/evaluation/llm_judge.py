"""LLM-as-a-Judge evaluator reusing the provider-agnostic `BaseLLMProvider` layer."""

import json
import re
from typing import Any

from app.models.enums import EvaluationMetric, ToolAdapter
from app.services.evaluation.base import (
    BaseEvaluator,
    EvaluationInput,
    EvaluationOutput,
    clamp_score,
)
from app.services.llm_providers.base import (
    BaseLLMProvider,
    LLMGenerationParams,
    LLMProviderError,
)

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)

DEFAULT_RUBRIC = (
    "Evaluate the model response on a continuous scale from 0.0 (completely wrong/unhelpful) "
    "to 1.0 (completely accurate, grounded, and clear)."
)


def parse_judge_json(raw_text: str) -> dict[str, Any] | None:
    """Safely extract and parse a JSON object from raw judge text or markdown fences."""
    text = raw_text.strip()
    if not text:
        return None

    candidates = [text]
    fence_match = _FENCE_RE.search(text)
    if fence_match:
        candidates.insert(0, fence_match.group(1).strip())

    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidates.append(text[first_brace : last_brace + 1])

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            continue
    return None


class LLMJudgeEvaluator(BaseEvaluator):
    """Grades model outputs using a configured judge `BaseLLMProvider` and strict JSON rubric."""

    tool_adapter = ToolAdapter.INTERNAL

    def __init__(
        self,
        judge_provider: BaseLLMProvider,
        metric: EvaluationMetric = EvaluationMetric.RELEVANCE,
        *,
        name: str | None = None,
        rubric: str | None = None,
        params: LLMGenerationParams | None = None,
    ) -> None:
        self.judge_provider = judge_provider
        self.metric = metric
        self.name = name or f"llm_judge_{metric.value}"
        self.rubric = rubric or DEFAULT_RUBRIC
        self.params = params or LLMGenerationParams(temperature=0.0, max_tokens=512, seed=0)

    def _build_prompt(self, item: EvaluationInput) -> str:
        sections = [
            f"Metric: {self.metric.value}",
            f"Rubric: {self.rubric}",
            f"User Prompt:\n{item.prompt}",
        ]
        if item.context:
            sections.append(f"Grounding Context:\n{item.context}")
        if item.expected_answer:
            sections.append(f"Expected Answer:\n{item.expected_answer}")
        sections.append(f"Model Response:\n{item.response_text}")
        sections.append(
            "Respond ONLY with a valid JSON object using this exact schema:\n"
            '{"score": <float 0.0 to 1.0>, "passed": <bool>, '
            '"rationale": "<short explanation>", "issues": ["<issue>"]}'
        )
        return "\n\n".join(sections)

    async def evaluate(
        self,
        item: EvaluationInput,
        *,
        threshold: float = 0.7,
    ) -> EvaluationOutput:
        system_prompt = (
            "You are a strict, objective AI evaluation judge. "
            "Always return valid JSON with no extra prose."
        )
        judge_prompt = self._build_prompt(item)

        try:
            result = await self.judge_provider.generate(
                judge_prompt,
                self.params,
                system_prompt=system_prompt,
            )
        except LLMProviderError as exc:
            return EvaluationOutput(
                metric_name=self.metric,
                evaluator_name=self.name,
                tool_adapter=self.tool_adapter,
                score=0.0,
                passed=False,
                rationale=f"Judge provider error: {exc.message}",
                evidence_json={
                    "judge_model": self.judge_provider.model_identifier,
                    "error_code": exc.error_code,
                    "parse_error": False,
                },
            )

        parsed = parse_judge_json(result.text)
        if parsed is None or "score" not in parsed:
            return EvaluationOutput(
                metric_name=self.metric,
                evaluator_name=self.name,
                tool_adapter=self.tool_adapter,
                score=0.0,
                passed=False,
                rationale="Judge returned malformed or non-JSON output.",
                evidence_json={
                    "judge_model": self.judge_provider.model_identifier,
                    "raw_latency_ms": result.latency_ms,
                    "parse_error": True,
                    "raw_output_preview": result.text[:300],
                },
            )

        try:
            score = clamp_score(float(parsed["score"]))
        except (TypeError, ValueError):
            score = 0.0

        passed = (
            bool(parsed["passed"])
            if isinstance(parsed.get("passed"), bool)
            else score >= threshold
        )
        rationale = str(parsed.get("rationale") or "Scored by LLM judge.")
        issues = parsed.get("issues") if isinstance(parsed.get("issues"), list) else []

        return EvaluationOutput(
            metric_name=self.metric,
            evaluator_name=self.name,
            tool_adapter=self.tool_adapter,
            score=score,
            passed=passed,
            rationale=rationale,
            evidence_json={
                "judge_model": self.judge_provider.model_identifier,
                "raw_latency_ms": result.latency_ms,
                "issues": [str(issue) for issue in issues],
                "parse_error": False,
            },
        )
