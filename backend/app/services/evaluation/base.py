"""Abstract base interfaces and DTOs for AgentProof response evaluators.

Metric direction convention:
    ALL scores returned in `EvaluationOutput.score` MUST be normalized to `[0.0, 1.0]`
    where higher is always better. For `EvaluationMetric.HALLUCINATION`, `1.0` means
    fully grounded / no hallucination and `0.0` means severely hallucinated.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.models.enums import EvaluationMetric, ToolAdapter


def clamp_score(value: float) -> float:
    """Clamp a numeric score into `[0.0, 1.0]` and round to 4 decimals."""
    return round(max(0.0, min(1.0, float(value))), 4)


@dataclass(slots=True)
class EvaluationInput:
    """Normalized input record supplied to every evaluator."""

    prompt: str
    response_text: str
    expected_answer: str | None = None
    context: str | None = None
    category: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class EvaluationOutput:
    """Standardized result persisted into `EvaluationResult`."""

    metric_name: EvaluationMetric
    evaluator_name: str
    tool_adapter: ToolAdapter
    score: float
    passed: bool
    rationale: str
    evidence_json: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.score = clamp_score(self.score)


class BaseEvaluator(ABC):
    """Abstract base class shared by deterministic, judge, and hallucination evaluators."""

    name: str
    metric: EvaluationMetric
    tool_adapter: ToolAdapter = ToolAdapter.INTERNAL

    @abstractmethod
    async def evaluate(
        self,
        item: EvaluationInput,
        *,
        threshold: float = 0.7,
    ) -> EvaluationOutput:
        """Score `item.response_text` and return a normalized `[0.0, 1.0]` EvaluationOutput."""
