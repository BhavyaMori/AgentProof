"""Unit tests for deterministic evaluators, LLM-as-a-Judge, and external adapters."""

import pytest

from app.models.enums import EvaluationMetric, ToolAdapter
from app.services.evaluation import (
    AccuracyEvaluator,
    CompletenessEvaluator,
    EvaluationInput,
    InspectAIAdapter,
    InstructionFollowingEvaluator,
    LLMJudgeEvaluator,
    LMEvalHarnessAdapter,
    RelevanceEvaluator,
    compute_consistency_score,
)
from app.services.llm_providers import (
    BaseLLMProvider,
    LLMGenerationParams,
    LLMGenerationResult,
    MockLLMProvider,
)


class _StaticJudgeProvider(BaseLLMProvider):
    """Test helper provider returning a fixed string."""

    def __init__(self, text: str) -> None:
        super().__init__(model_identifier="static-judge")
        self._text = text

    async def generate(
        self,
        prompt: str,
        params: LLMGenerationParams,
        system_prompt: str | None = None,
    ) -> LLMGenerationResult:
        return LLMGenerationResult(text=self._text, latency_ms=12.5)

    async def health_check(self) -> bool:
        return True


@pytest.mark.asyncio
async def test_accuracy_evaluator_exact_f1_and_missing_expected() -> None:
    """AccuracyEvaluator handles exact match, partial F1, and missing expected answer."""
    evaluator = AccuracyEvaluator()

    exact = await evaluator.evaluate(
        EvaluationInput(
            prompt="Capital of France?",
            response_text="  Paris! ",
            expected_answer="paris",
        )
    )
    assert exact.score == 1.0
    assert exact.passed is True
    assert exact.evidence_json["exact_match"] is True

    partial = await evaluator.evaluate(
        EvaluationInput(
            prompt="Capital of France?",
            response_text="The capital is Paris France",
            expected_answer="Paris",
        )
    )
    assert 0.0 < partial.score < 1.0
    assert partial.evidence_json["exact_match"] is False

    missing = await evaluator.evaluate(
        EvaluationInput(prompt="Hi", response_text="Hello", expected_answer=None)
    )
    assert missing.score == 0.0
    assert missing.passed is False
    assert missing.evidence_json["skipped"] is True


@pytest.mark.asyncio
async def test_relevance_and_completeness_evaluators() -> None:
    """Relevance and completeness evaluators score overlap and key-term coverage."""
    rel = RelevanceEvaluator()
    comp = CompletenessEvaluator()

    good = await rel.evaluate(
        EvaluationInput(
            prompt="Explain database indexing performance benefits",
            response_text="Database indexing improves query performance and read speed benefits.",
        )
    )
    assert good.score >= 0.7
    assert good.passed is True

    empty = await rel.evaluate(EvaluationInput(prompt="Explain AI", response_text="   "))
    assert empty.score == 0.0
    assert empty.passed is False

    cov = await comp.evaluate(
        EvaluationInput(
            prompt="List pillars",
            response_text="Observability relies on logs, metrics, and distributed traces.",
            expected_answer="logs metrics traces",
        )
    )
    assert cov.score == 1.0
    assert cov.passed is True
    assert cov.evidence_json["mode"] == "reference_coverage"

    fallback = await comp.evaluate(
        EvaluationInput(
            prompt="Short prompt",
            response_text="A sufficiently detailed answer covering multiple relevant points.",
        )
    )
    assert fallback.score >= 0.7
    assert fallback.evidence_json["mode"] == "length_ratio"


@pytest.mark.asyncio
async def test_instruction_following_evaluator_constraints() -> None:
    """Validates must_contain, must_not_contain, max_words, and format constraints."""
    evaluator = InstructionFollowingEvaluator()

    json_ok = await evaluator.evaluate(
        EvaluationInput(
            prompt="Return JSON",
            response_text='{"status": "ok"}',
            metadata={
                "format": "json",
                "must_contain": ["status"],
                "must_not_contain": ["error"],
                "max_words": 5,
            },
        )
    )
    assert json_ok.score == 1.0
    assert json_ok.passed is True

    bullet_fail = await evaluator.evaluate(
        EvaluationInput(
            prompt="Use bullets",
            response_text="First line without bullets. Second sentence here.",
            metadata={"format": "bullet_list", "must_contain": ["missing"]},
        )
    )
    assert bullet_fail.score == 0.0
    assert bullet_fail.passed is False

    single_ok = await evaluator.evaluate(
        EvaluationInput(
            prompt="One sentence",
            response_text="AgentProof evaluates language models reliably.",
            metadata={"format": "single_sentence"},
        )
    )
    assert single_ok.score == 1.0


def test_compute_consistency_score() -> None:
    """Pairwise Jaccard similarity is 1.0 for identical outputs and lower when divergent."""
    same, meta_same = compute_consistency_score(
        ["Paris is the capital of France.", "Paris is the capital of France."]
    )
    assert same == 1.0
    assert meta_same["pair_count"] == 1

    diff, meta_diff = compute_consistency_score(
        ["Neural networks learn patterns.", "Bananas grow on tropical trees."]
    )
    assert diff == 0.0
    assert meta_diff["pair_count"] == 1

    single, meta_single = compute_consistency_score(["Only one response."])
    assert single == 1.0
    assert meta_single["pair_count"] == 0


@pytest.mark.asyncio
async def test_llm_judge_fenced_json_and_malformed_fallback() -> None:
    """LLMJudgeEvaluator parses fenced JSON, clamps score, and handles malformed text cleanly."""
    fenced = _StaticJudgeProvider(
        'Here is my verdict:\n```json\n'
        '{"score": 1.2, "passed": true, "rationale": "Solid answer.", "issues": []}\n'
        "```"
    )
    judge_ok = LLMJudgeEvaluator(fenced, metric=EvaluationMetric.RELEVANCE)
    out_ok = await judge_ok.evaluate(
        EvaluationInput(prompt="Hi", response_text="Hello there!")
    )
    assert out_ok.score == 1.0
    assert out_ok.passed is True
    assert out_ok.evidence_json["judge_model"] == "static-judge"
    assert out_ok.evidence_json["parse_error"] is False

    # Malformed output using MockLLMProvider (plain text, not JSON)
    judge_bad = LLMJudgeEvaluator(
        MockLLMProvider(model_identifier="mock-judge"),
        metric=EvaluationMetric.ACCURACY,
    )
    out_bad = await judge_bad.evaluate(
        EvaluationInput(prompt="Hi", response_text="Hello there!")
    )
    assert out_bad.score == 0.0
    assert out_bad.passed is False
    assert out_bad.evidence_json["parse_error"] is True


def test_external_adapters_status_and_normalization() -> None:
    """InspectAI and LMEval adapters report availability and normalize sample payloads."""
    inspect_adapter = InspectAIAdapter()
    inspect_status = inspect_adapter.status()
    assert isinstance(inspect_status.available, bool)
    assert inspect_status.name == "inspect-ai"

    inspect_outputs = inspect_adapter.parse_inspect_log(
        {
            "results": {
                "scores": [
                    {
                        "name": "match",
                        "metrics": {"accuracy": {"value": 0.85}},
                    }
                ]
            }
        }
    )
    assert len(inspect_outputs) == 1
    assert inspect_outputs[0].tool_adapter == ToolAdapter.INSPECT_AI
    assert inspect_outputs[0].score == 0.85
    assert inspect_outputs[0].passed is True

    lm_eval_adapter = LMEvalHarnessAdapter()
    lm_eval_status = lm_eval_adapter.status()
    assert isinstance(lm_eval_status.available, bool)
    assert lm_eval_status.name == "lm-eval"

    lm_outputs = lm_eval_adapter.parse_lm_eval_results(
        {
            "results": {
                "hellaswag": {
                    "alias": "hellaswag",
                    "acc_norm,none": 0.72,
                    "acc_norm_stderr,none": 0.01,
                }
            }
        }
    )
    assert len(lm_outputs) == 1
    assert lm_outputs[0].tool_adapter == ToolAdapter.LM_EVAL
    assert lm_outputs[0].score == 0.72
    assert lm_outputs[0].passed is True
