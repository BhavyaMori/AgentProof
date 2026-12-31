"""Public exports for AgentProof's evaluation engine."""

from app.services.evaluation.base import (
    BaseEvaluator,
    EvaluationInput,
    EvaluationOutput,
    clamp_score,
)
from app.services.evaluation.external_adapters import (
    ExternalAdapterStatus,
    InspectAIAdapter,
    LMEvalHarnessAdapter,
)
from app.services.evaluation.llm_judge import LLMJudgeEvaluator, parse_judge_json
from app.services.evaluation.metrics import (
    AccuracyEvaluator,
    CompletenessEvaluator,
    InstructionFollowingEvaluator,
    RelevanceEvaluator,
    compute_consistency_score,
)
from app.services.evaluation.registry import build_evaluator, list_available_evaluators

__all__ = [
    "AccuracyEvaluator",
    "BaseEvaluator",
    "CompletenessEvaluator",
    "EvaluationInput",
    "EvaluationOutput",
    "ExternalAdapterStatus",
    "InspectAIAdapter",
    "InstructionFollowingEvaluator",
    "LLMJudgeEvaluator",
    "LMEvalHarnessAdapter",
    "RelevanceEvaluator",
    "build_evaluator",
    "clamp_score",
    "compute_consistency_score",
    "list_available_evaluators",
    "parse_judge_json",
]
