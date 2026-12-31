"""Registry of built-in evaluators and optional external evaluation tool adapters."""

from dataclasses import dataclass
from typing import Any

from app.models.enums import EvaluationMetric, ToolAdapter
from app.services.evaluation.base import BaseEvaluator
from app.services.evaluation.external_adapters import InspectAIAdapter, LMEvalHarnessAdapter
from app.services.evaluation.llm_judge import LLMJudgeEvaluator
from app.services.evaluation.metrics import (
    AccuracyEvaluator,
    CompletenessEvaluator,
    InstructionFollowingEvaluator,
    RelevanceEvaluator,
)
from app.services.hallucination import HallucinationDetector
from app.services.llm_providers.base import BaseLLMProvider


@dataclass(frozen=True, slots=True)
class _EvaluatorSpec:
    name: str
    metric: EvaluationMetric
    tool_adapter: ToolAdapter
    requires_judge_model: bool
    description: str


_BUILTIN_SPECS: tuple[_EvaluatorSpec, ...] = (
    _EvaluatorSpec(
        name="accuracy",
        metric=EvaluationMetric.ACCURACY,
        tool_adapter=ToolAdapter.INTERNAL,
        requires_judge_model=False,
        description="Exact normalized match and token F1 against expected_answer.",
    ),
    _EvaluatorSpec(
        name="relevance",
        metric=EvaluationMetric.RELEVANCE,
        tool_adapter=ToolAdapter.INTERNAL,
        requires_judge_model=False,
        description="Meaningful prompt-to-response token overlap (stopword-filtered).",
    ),
    _EvaluatorSpec(
        name="completeness",
        metric=EvaluationMetric.COMPLETENESS,
        tool_adapter=ToolAdapter.INTERNAL,
        requires_judge_model=False,
        description="Key-term coverage against expected_answer or length ratio fallback.",
    ),
    _EvaluatorSpec(
        name="instruction_following",
        metric=EvaluationMetric.INSTRUCTION_FOLLOWING,
        tool_adapter=ToolAdapter.INTERNAL,
        requires_judge_model=False,
        description="Checks must_contain, must_not_contain, max_words, and format constraints.",
    ),
    _EvaluatorSpec(
        name="hallucination_detector",
        metric=EvaluationMetric.HALLUCINATION,
        tool_adapter=ToolAdapter.INTERNAL,
        requires_judge_model=False,
        description=(
            "Claim-level groundedness and numeric contradiction check "
            "(1.0 = grounded, 0.0 = hallucinated)."
        ),
    ),
    _EvaluatorSpec(
        name="llm_judge_relevance",
        metric=EvaluationMetric.RELEVANCE,
        tool_adapter=ToolAdapter.INTERNAL,
        requires_judge_model=True,
        description="LLM-as-a-Judge relevance scoring via a registered judge model.",
    ),
    _EvaluatorSpec(
        name="llm_judge_accuracy",
        metric=EvaluationMetric.ACCURACY,
        tool_adapter=ToolAdapter.INTERNAL,
        requires_judge_model=True,
        description="LLM-as-a-Judge accuracy scoring via a registered judge model.",
    ),
)


def list_available_evaluators() -> list[dict[str, Any]]:
    """Return metadata for built-in evaluators and optional external harness adapters."""
    entries: list[dict[str, Any]] = [
        {
            "name": spec.name,
            "metric": spec.metric.value,
            "tool_adapter": spec.tool_adapter.value,
            "available": True,
            "requires_judge_model": spec.requires_judge_model,
            "description": spec.description,
            "reason": None,
        }
        for spec in _BUILTIN_SPECS
    ]

    inspect_status = InspectAIAdapter().status()
    entries.append(
        {
            "name": "inspect_ai",
            "metric": EvaluationMetric.ACCURACY.value,
            "tool_adapter": ToolAdapter.INSPECT_AI.value,
            "available": inspect_status.available,
            "requires_judge_model": False,
            "description": (
                f"Inspect AI adapter (version {inspect_status.version})"
                if inspect_status.available and inspect_status.version
                else "Inspect AI external benchmark harness adapter."
            ),
            "reason": inspect_status.reason,
        }
    )

    lm_eval_status = LMEvalHarnessAdapter().status()
    entries.append(
        {
            "name": "lm_eval",
            "metric": EvaluationMetric.ACCURACY.value,
            "tool_adapter": ToolAdapter.LM_EVAL.value,
            "available": lm_eval_status.available,
            "requires_judge_model": False,
            "description": (
                f"lm-evaluation-harness adapter (version {lm_eval_status.version})"
                if lm_eval_status.available and lm_eval_status.version
                else "EleutherAI lm-evaluation-harness external adapter."
            ),
            "reason": lm_eval_status.reason,
        }
    )

    return entries


def build_evaluator(
    name: str,
    *,
    judge_provider: BaseLLMProvider | None = None,
) -> BaseEvaluator:
    """Instantiate a registered evaluator by name."""
    if name == "accuracy":
        return AccuracyEvaluator()
    if name == "relevance":
        return RelevanceEvaluator()
    if name == "completeness":
        return CompletenessEvaluator()
    if name == "instruction_following":
        return InstructionFollowingEvaluator()
    if name == "hallucination_detector":
        return HallucinationDetector(judge_provider=judge_provider)
    if name == "llm_judge_relevance":
        if judge_provider is None:
            raise ValueError("Evaluator 'llm_judge_relevance' requires a judge_provider.")
        return LLMJudgeEvaluator(
            judge_provider,
            metric=EvaluationMetric.RELEVANCE,
            name="llm_judge_relevance",
        )
    if name == "llm_judge_accuracy":
        if judge_provider is None:
            raise ValueError("Evaluator 'llm_judge_accuracy' requires a judge_provider.")
        return LLMJudgeEvaluator(
            judge_provider,
            metric=EvaluationMetric.ACCURACY,
            name="llm_judge_accuracy",
        )

    raise ValueError(f"Unknown evaluator '{name}'.")
