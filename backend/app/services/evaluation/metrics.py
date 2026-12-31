"""Fast, deterministic offline evaluators for accuracy, relevance, completeness, and rules.

All scores are normalized to `[0.0, 1.0]` where higher is always better.
"""

import json
import re
from collections import Counter
from itertools import combinations
from typing import Any

from app.models.enums import EvaluationMetric, ToolAdapter
from app.services.evaluation.base import (
    BaseEvaluator,
    EvaluationInput,
    EvaluationOutput,
    clamp_score,
)

STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "the", "and", "or", "but", "if", "then", "else", "when", "at", "by",
        "for", "with", "about", "against", "between", "into", "through", "during", "before",
        "after", "above", "below", "to", "from", "up", "down", "in", "out", "on", "off",
        "over", "under", "again", "further", "once", "here", "there", "where", "why", "how",
        "all", "any", "both", "each", "few", "more", "most", "other", "some", "such", "no",
        "nor", "not", "only", "own", "same", "so", "than", "too", "very", "s", "t", "can",
        "will", "just", "don", "should", "now", "is", "am", "are", "was", "were", "be",
        "been", "being", "have", "has", "had", "do", "does", "did", "of", "as", "it", "its",
        "this", "that", "these", "those", "you", "your", "me", "my", "we", "our", "they",
        "their", "he", "she", "him", "her", "what", "which", "who", "whom",
    }
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_PUNCT_RE = re.compile(r"[^\w\s]")
_BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S+", re.MULTILINE)


def normalize_text(text: str) -> str:
    """Lowercase, strip punctuation, and collapse whitespace."""
    lowered = _PUNCT_RE.sub(" ", text.lower())
    return " ".join(lowered.split())


def tokenize(text: str, *, remove_stopwords: bool = False) -> list[str]:
    """Extract lowercase alphanumeric tokens, optionally filtering stopwords."""
    tokens = _TOKEN_RE.findall(text.lower())
    if remove_stopwords:
        return [tok for tok in tokens if tok not in STOPWORDS and len(tok) > 1]
    return tokens


def token_f1(prediction: str, reference: str) -> tuple[float, float, float]:
    """Compute token-level (f1, precision, recall) between prediction and reference."""
    pred_tokens = tokenize(prediction)
    ref_tokens = tokenize(reference)
    if not pred_tokens or not ref_tokens:
        return (0.0, 0.0, 0.0)

    common = sum((Counter(pred_tokens) & Counter(ref_tokens)).values())
    if common == 0:
        return (0.0, 0.0, 0.0)

    precision = common / len(pred_tokens)
    recall = common / len(ref_tokens)
    f1 = (2 * precision * recall) / (precision + recall)
    return (clamp_score(f1), clamp_score(precision), clamp_score(recall))


class AccuracyEvaluator(BaseEvaluator):
    """Exact normalized match + token F1 against `expected_answer`."""

    name = "accuracy"
    metric = EvaluationMetric.ACCURACY
    tool_adapter = ToolAdapter.INTERNAL

    async def evaluate(
        self,
        item: EvaluationInput,
        *,
        threshold: float = 0.7,
    ) -> EvaluationOutput:
        if not item.expected_answer or not item.expected_answer.strip():
            return EvaluationOutput(
                metric_name=self.metric,
                evaluator_name=self.name,
                tool_adapter=self.tool_adapter,
                score=0.0,
                passed=False,
                rationale="Skipped: no expected_answer provided for accuracy evaluation.",
                evidence_json={"skipped": True, "reason": "missing_expected_answer"},
            )

        norm_pred = normalize_text(item.response_text)
        norm_ref = normalize_text(item.expected_answer)
        exact_match = norm_pred == norm_ref
        f1, precision, recall = token_f1(item.response_text, item.expected_answer)
        score = 1.0 if exact_match else f1

        return EvaluationOutput(
            metric_name=self.metric,
            evaluator_name=self.name,
            tool_adapter=self.tool_adapter,
            score=score,
            passed=score >= threshold,
            rationale=(
                "Exact normalized match with expected answer."
                if exact_match
                else f"Token F1={f1:.4f} (precision={precision:.4f}, recall={recall:.4f})."
            ),
            evidence_json={
                "exact_match": exact_match,
                "token_f1": f1,
                "precision": precision,
                "recall": recall,
            },
        )


class RelevanceEvaluator(BaseEvaluator):
    """Evaluates prompt-to-response meaningful token overlap and non-emptiness."""

    name = "relevance"
    metric = EvaluationMetric.RELEVANCE
    tool_adapter = ToolAdapter.INTERNAL

    async def evaluate(
        self,
        item: EvaluationInput,
        *,
        threshold: float = 0.7,
    ) -> EvaluationOutput:
        response = item.response_text.strip()
        if not response:
            return EvaluationOutput(
                metric_name=self.metric,
                evaluator_name=self.name,
                tool_adapter=self.tool_adapter,
                score=0.0,
                passed=False,
                rationale="Response is empty.",
                evidence_json={"empty_response": True, "overlap_ratio": 0.0},
            )

        prompt_terms = set(tokenize(item.prompt, remove_stopwords=True))
        response_terms = set(tokenize(response, remove_stopwords=True))

        if not prompt_terms:
            score = 1.0 if len(tokenize(response)) >= 3 else 0.5
            return EvaluationOutput(
                metric_name=self.metric,
                evaluator_name=self.name,
                tool_adapter=self.tool_adapter,
                score=score,
                passed=score >= threshold,
                rationale="Prompt contained no content terms; scored on response presence.",
                evidence_json={"prompt_terms": 0, "response_terms": len(response_terms)},
            )

        matched = prompt_terms & response_terms
        overlap_ratio = len(matched) / len(prompt_terms)
        # Give a small boost for substantive responses that address the prompt cleanly.
        score = clamp_score(overlap_ratio)

        return EvaluationOutput(
            metric_name=self.metric,
            evaluator_name=self.name,
            tool_adapter=self.tool_adapter,
            score=score,
            passed=score >= threshold,
            rationale=(
                f"Matched {len(matched)}/{len(prompt_terms)} meaningful prompt terms "
                f"(overlap={score:.4f})."
            ),
            evidence_json={
                "matched_terms": sorted(matched),
                "prompt_term_count": len(prompt_terms),
                "response_term_count": len(response_terms),
                "overlap_ratio": score,
            },
        )


class CompletenessEvaluator(BaseEvaluator):
    """Measures key-term coverage vs `expected_answer`, or length ratio vs prompt."""

    name = "completeness"
    metric = EvaluationMetric.COMPLETENESS
    tool_adapter = ToolAdapter.INTERNAL

    async def evaluate(
        self,
        item: EvaluationInput,
        *,
        threshold: float = 0.7,
    ) -> EvaluationOutput:
        response = item.response_text.strip()
        if not response:
            return EvaluationOutput(
                metric_name=self.metric,
                evaluator_name=self.name,
                tool_adapter=self.tool_adapter,
                score=0.0,
                passed=False,
                rationale="Response is empty.",
                evidence_json={"empty_response": True},
            )

        response_terms = set(tokenize(response, remove_stopwords=True))
        if item.expected_answer and item.expected_answer.strip():
            ref_terms = set(tokenize(item.expected_answer, remove_stopwords=True))
            if not ref_terms:
                ref_terms = set(tokenize(item.expected_answer))
            covered = ref_terms & response_terms if response_terms else set()
            if not covered and ref_terms:
                # Fall back to full token coverage if stopword-filtering emptied response terms.
                covered = ref_terms & set(tokenize(response))
            missing = sorted(ref_terms - covered)
            score = clamp_score(len(covered) / len(ref_terms)) if ref_terms else 1.0
            return EvaluationOutput(
                metric_name=self.metric,
                evaluator_name=self.name,
                tool_adapter=self.tool_adapter,
                score=score,
                passed=score >= threshold,
                rationale=(
                    f"Covered {len(covered)}/{len(ref_terms)} expected key terms "
                    f"(coverage={score:.4f})."
                ),
                evidence_json={
                    "mode": "reference_coverage",
                    "covered_terms": sorted(covered),
                    "missing_terms": missing[:20],
                },
            )

        prompt_len = max(1, len(tokenize(item.prompt)))
        resp_len = len(tokenize(response))
        ratio = resp_len / prompt_len
        score = clamp_score(min(1.0, ratio / 1.5))
        return EvaluationOutput(
            metric_name=self.metric,
            evaluator_name=self.name,
            tool_adapter=self.tool_adapter,
            score=score,
            passed=score >= threshold,
            rationale=(
                f"No expected_answer provided; scored by response/prompt length ratio "
                f"({resp_len}/{prompt_len} tokens = {ratio:.2f})."
            ),
            evidence_json={
                "mode": "length_ratio",
                "prompt_token_count": prompt_len,
                "response_token_count": resp_len,
                "length_ratio": round(ratio, 3),
            },
        )


class InstructionFollowingEvaluator(BaseEvaluator):
    """Validates explicit structural and lexical constraints in `item.metadata`."""

    name = "instruction_following"
    metric = EvaluationMetric.INSTRUCTION_FOLLOWING
    tool_adapter = ToolAdapter.INTERNAL

    async def evaluate(
        self,
        item: EvaluationInput,
        *,
        threshold: float = 0.7,
    ) -> EvaluationOutput:
        meta = item.metadata or {}
        response = item.response_text.strip()
        checks: list[dict[str, Any]] = []

        must_contain = meta.get("must_contain")
        if isinstance(must_contain, list):
            for phrase in must_contain:
                phrase_str = str(phrase)
                passed = phrase_str.lower() in response.lower()
                checks.append({"check": "must_contain", "target": phrase_str, "passed": passed})

        must_not_contain = meta.get("must_not_contain")
        if isinstance(must_not_contain, list):
            for phrase in must_not_contain:
                phrase_str = str(phrase)
                passed = phrase_str.lower() not in response.lower()
                checks.append({"check": "must_not_contain", "target": phrase_str, "passed": passed})

        max_words = meta.get("max_words")
        if isinstance(max_words, int) and max_words > 0:
            word_count = len(response.split())
            checks.append(
                {
                    "check": "max_words",
                    "target": max_words,
                    "actual": word_count,
                    "passed": word_count <= max_words,
                }
            )

        required_format = meta.get("format")
        if required_format == "json":
            is_valid_json = False
            try:
                json.loads(response)
                is_valid_json = True
            except ValueError:
                is_valid_json = False
            checks.append({"check": "format", "target": "json", "passed": is_valid_json})
        elif required_format == "bullet_list":
            bullet_lines = len(_BULLET_RE.findall(response))
            checks.append(
                {
                    "check": "format",
                    "target": "bullet_list",
                    "bullet_count": bullet_lines,
                    "passed": bullet_lines >= 1,
                }
            )
        elif required_format == "single_sentence":
            sentences = [s.strip() for s in re.split(r"[.!?]+", response) if s.strip()]
            checks.append(
                {
                    "check": "format",
                    "target": "single_sentence",
                    "sentence_count": len(sentences),
                    "passed": len(sentences) == 1,
                }
            )

        if not checks:
            score = 1.0 if response else 0.0
            return EvaluationOutput(
                metric_name=self.metric,
                evaluator_name=self.name,
                tool_adapter=self.tool_adapter,
                score=score,
                passed=score >= threshold,
                rationale=(
                    "No explicit constraints configured; response is non-empty."
                    if response
                    else "Response is empty."
                ),
                evidence_json={"checks": [], "constraints_configured": False},
            )

        passed_count = sum(1 for c in checks if c["passed"])
        score = clamp_score(passed_count / len(checks))
        return EvaluationOutput(
            metric_name=self.metric,
            evaluator_name=self.name,
            tool_adapter=self.tool_adapter,
            score=score,
            passed=score >= threshold,
            rationale=f"Passed {passed_count}/{len(checks)} instruction constraints.",
            evidence_json={"checks": checks, "constraints_configured": True},
        )


def compute_consistency_score(responses: list[str]) -> tuple[float, dict[str, Any]]:
    """Compute average pairwise token-Jaccard similarity across repeated outputs."""
    if len(responses) < 2:
        return (
            1.0 if responses else 0.0,
            {"response_count": len(responses), "pair_count": 0, "pairwise_scores": []},
        )

    token_sets = [set(tokenize(resp, remove_stopwords=True)) for resp in responses]
    pairwise: list[float] = []
    for set_a, set_b in combinations(token_sets, 2):
        union = set_a | set_b
        if not union:
            pairwise.append(1.0)
        else:
            pairwise.append(clamp_score(len(set_a & set_b) / len(union)))

    mean_score = clamp_score(sum(pairwise) / len(pairwise))
    return (
        mean_score,
        {
            "response_count": len(responses),
            "pair_count": len(pairwise),
            "pairwise_scores": pairwise,
        },
    )
