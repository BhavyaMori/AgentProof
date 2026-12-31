"""Gracefully degrading adapters for `inspect-ai` and `lm-evaluation-harness`."""

import importlib.metadata
import importlib.util
from dataclasses import dataclass
from typing import Any

from app.models.enums import EvaluationMetric, ToolAdapter
from app.services.evaluation.base import EvaluationOutput, clamp_score


@dataclass(slots=True)
class ExternalAdapterStatus:
    """Runtime availability report for an optional external evaluation framework."""

    name: str
    available: bool
    version: str | None = None
    reason: str | None = None


def _detect_package(module_name: str, dist_name: str) -> ExternalAdapterStatus:
    spec = importlib.util.find_spec(module_name)
    if spec is None:
        return ExternalAdapterStatus(
            name=dist_name,
            available=False,
            version=None,
            reason=f"Optional package '{dist_name}' is not installed in this environment.",
        )
    try:
        version = importlib.metadata.version(dist_name)
    except importlib.metadata.PackageNotFoundError:
        version = None
    return ExternalAdapterStatus(name=dist_name, available=True, version=version, reason=None)


class InspectAIAdapter:
    """Availability checker and log normalizer for `inspect-ai`."""

    module_name = "inspect_ai"
    dist_name = "inspect-ai"
    tool_adapter = ToolAdapter.INSPECT_AI

    def status(self) -> ExternalAdapterStatus:
        """Return whether `inspect-ai` is installed and importable."""
        return _detect_package(self.module_name, self.dist_name)

    def parse_inspect_log(
        self,
        log_dict: dict[str, Any],
        *,
        threshold: float = 0.7,
    ) -> list[EvaluationOutput]:
        """Normalize an Inspect AI evaluation log dict into AgentProof EvaluationOutputs."""
        outputs: list[EvaluationOutput] = []
        results = log_dict.get("results", {})
        scores = results.get("scores", []) if isinstance(results, dict) else []

        for score_entry in scores:
            if not isinstance(score_entry, dict):
                continue
            scorer_name = str(score_entry.get("name", "inspect_scorer"))
            metrics = score_entry.get("metrics", {})
            if not isinstance(metrics, dict):
                continue
            for metric_key, metric_obj in metrics.items():
                raw_val = metric_obj.get("value") if isinstance(metric_obj, dict) else metric_obj
                if not isinstance(raw_val, (int, float)):
                    continue
                normalized = clamp_score(float(raw_val))
                outputs.append(
                    EvaluationOutput(
                        metric_name=EvaluationMetric.ACCURACY,
                        evaluator_name=f"inspect_ai:{scorer_name}",
                        tool_adapter=self.tool_adapter,
                        score=normalized,
                        passed=normalized >= threshold,
                        rationale=f"Imported Inspect AI metric '{metric_key}'={normalized:.4f}.",
                        evidence_json={
                            "source_metric": str(metric_key),
                            "scorer": scorer_name,
                        },
                    )
                )
        return outputs


class LMEvalHarnessAdapter:
    """Availability checker and results normalizer for `lm-evaluation-harness`."""

    module_name = "lm_eval"
    dist_name = "lm-eval"
    tool_adapter = ToolAdapter.LM_EVAL

    def status(self) -> ExternalAdapterStatus:
        """Return whether `lm_eval` is installed and importable."""
        return _detect_package(self.module_name, self.dist_name)

    def parse_lm_eval_results(
        self,
        results_dict: dict[str, Any],
        *,
        threshold: float = 0.7,
    ) -> list[EvaluationOutput]:
        """Normalize an `lm-evaluation-harness` output dict into AgentProof EvaluationOutputs."""
        outputs: list[EvaluationOutput] = []
        tasks = results_dict.get("results", {})
        if not isinstance(tasks, dict):
            return outputs

        for task_name, task_metrics in tasks.items():
            if not isinstance(task_metrics, dict):
                continue
            for metric_key, raw_val in task_metrics.items():
                if metric_key == "alias" or "stderr" in metric_key:
                    continue
                if not isinstance(raw_val, (int, float)):
                    continue
                normalized = clamp_score(float(raw_val))
                clean_metric = metric_key.split(",", 1)[0]
                outputs.append(
                    EvaluationOutput(
                        metric_name=EvaluationMetric.ACCURACY,
                        evaluator_name=f"lm_eval:{task_name}",
                        tool_adapter=self.tool_adapter,
                        score=normalized,
                        passed=normalized >= threshold,
                        rationale=(
                            f"Imported lm-eval task '{task_name}' "
                            f"metric '{clean_metric}'={normalized:.4f}."
                        ),
                        evidence_json={
                            "task": str(task_name),
                            "source_metric": str(metric_key),
                        },
                    )
                )
        return outputs
